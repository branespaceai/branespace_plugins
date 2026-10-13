#define _GNU_SOURCE

#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#if defined(__linux__)
#include <linux/close_range.h>
#include <linux/openat2.h>
#include <sys/syscall.h>

#ifndef AT_EMPTY_PATH
#define AT_EMPTY_PATH 0x1000
#endif

#ifndef RESOLVE_NO_XDEV
#define RESOLVE_NO_XDEV 0x01
#endif
#ifndef RESOLVE_NO_MAGICLINKS
#define RESOLVE_NO_MAGICLINKS 0x02
#endif
#ifndef RESOLVE_NO_SYMLINKS
#define RESOLVE_NO_SYMLINKS 0x04
#endif
#ifndef RESOLVE_BENEATH
#define RESOLVE_BENEATH 0x08
#endif

#define FIXTURE_MAX_ARGV 128U
#define FIXTURE_MAX_ARG_BYTES 65536U

static void fixed_error(int status_fd, const char *code) {
    if (status_fd >= 0) {
        (void)dprintf(status_fd, "ERROR code=%s\n", code);
    }
}

static bool write_all(int fd, const char *buffer, size_t length) {
    size_t offset = 0U;
    while (offset < length) {
        ssize_t count = write(fd, buffer + offset, length - offset);
        if (count < 0 && errno == EINTR) {
            continue;
        }
        if (count <= 0) {
            return false;
        }
        offset += (size_t)count;
    }
    return true;
}

static bool canonical_absolute_path(const char *path, bool allow_root) {
    const char *part;

    if (path == NULL || path[0] != '/' || path[1] == '\0') {
        return allow_root && path != NULL && strcmp(path, "/") == 0;
    }
    if (strstr(path, "//") != NULL || path[strlen(path) - 1] == '/') {
        return false;
    }
    part = path + 1;
    while (*part != '\0') {
        const char *end = strchr(part, '/');
        size_t length = end == NULL ? strlen(part) : (size_t)(end - part);
        if ((length == 1 && part[0] == '.') ||
            (length == 2 && part[0] == '.' && part[1] == '.')) {
            return false;
        }
        if (end == NULL) {
            break;
        }
        part = end + 1;
    }
    return true;
}

static int open_beneath_root(int root_fd, const char *absolute_path, int flags) {
    struct open_how how = {
        .flags = (uint64_t)flags,
        .mode = 0,
        .resolve = RESOLVE_BENEATH | RESOLVE_NO_MAGICLINKS |
                   RESOLVE_NO_SYMLINKS,
    };

    if (strcmp(absolute_path, "/") == 0) {
        return fcntl(root_fd, F_DUPFD_CLOEXEC, 5);
    }
    return (int)syscall(
        SYS_openat2,
        root_fd,
        absolute_path + 1,
        &how,
        sizeof(how)
    );
}

static bool same_fingerprint(const struct stat *left, const struct stat *right) {
    return left->st_dev == right->st_dev &&
           left->st_ino == right->st_ino &&
           left->st_mode == right->st_mode &&
           left->st_uid == right->st_uid &&
           left->st_gid == right->st_gid &&
           left->st_size == right->st_size &&
           left->st_mtim.tv_sec == right->st_mtim.tv_sec &&
           left->st_mtim.tv_nsec == right->st_mtim.tv_nsec &&
           left->st_ctim.tv_sec == right->st_ctim.tv_sec &&
           left->st_ctim.tv_nsec == right->st_ctim.tv_nsec;
}

static bool exact_elf(int fd) {
    unsigned char magic[4];
    ssize_t count = pread(fd, magic, sizeof(magic), 0);
    return count == (ssize_t)sizeof(magic) && magic[0] == 0x7f &&
           magic[1] == 'E' && magic[2] == 'L' && magic[3] == 'F';
}

static int duplicate_at_least_ten(int fd) {
    return fcntl(fd, F_DUPFD_CLOEXEC, 10);
}

static int install_exec_and_status_fds(int exec_fd, int status_fd) {
    int safe_exec = duplicate_at_least_ten(exec_fd);
    int safe_status;

    if (safe_exec < 0) {
        return -1;
    }
    safe_status = duplicate_at_least_ten(status_fd);
    if (safe_status < 0) {
        close(safe_exec);
        return -1;
    }
    if (dup3(safe_exec, 3, O_CLOEXEC) < 0 ||
        dup3(safe_status, 4, O_CLOEXEC) < 0) {
        close(safe_exec);
        close(safe_status);
        return -1;
    }
    close(safe_exec);
    close(safe_status);
    if (syscall(SYS_close_range, 5U, UINT_MAX, 0U) < 0) {
        return -1;
    }
    return 0;
}

static int parse_fd(const char *text) {
    char *end = NULL;
    long value;

    errno = 0;
    value = strtol(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0' || value < -1 ||
        value > INT_MAX) {
        return -2;
    }
    return (int)value;
}

int main(int argc, char **argv) {
    int status_fd;
    int ready_fd;
    int release_fd;
    const char *executable;
    const char *cwd;
    int root_fd = -1;
    int exec_fd = -1;
    int cwd_fd = -1;
    int exec_check_fd = -1;
    int cwd_check_fd = -1;
    struct stat exec_before;
    struct stat exec_after;
    struct stat cwd_before;
    struct stat cwd_after;
    size_t payload_argc;
    size_t total_arg_bytes;
    char **payload_argv = NULL;
    char *pwd = NULL;
    char *payload_env[6];
    size_t index;
    char release_byte;
    char acceptance[512];
    int acceptance_length;

    if (argc < 7) {
        return 64;
    }
    status_fd = parse_fd(argv[1]);
    ready_fd = parse_fd(argv[2]);
    release_fd = parse_fd(argv[3]);
    if (status_fd < 0 || ready_fd < -1 || release_fd < -1 ||
        ((ready_fd == -1) != (release_fd == -1))) {
        fixed_error(status_fd, "invalid_control_fd");
        return 64;
    }
    executable = argv[4];
    cwd = argv[5];
    if (strcmp(argv[6], "--") != 0) {
        fixed_error(status_fd, "invalid_frame");
        return 64;
    }
    if (!canonical_absolute_path(executable, false) ||
        !canonical_absolute_path(cwd, true)) {
        fixed_error(status_fd, "invalid_path");
        return 65;
    }

    payload_argc = 1U + (size_t)(argc - 7);
    if (payload_argc > FIXTURE_MAX_ARGV) {
        fixed_error(status_fd, "argv_count_exceeded");
        return 65;
    }
    total_arg_bytes = strlen(executable) + 1U;
    if (total_arg_bytes > FIXTURE_MAX_ARG_BYTES) {
        fixed_error(status_fd, "argv_bytes_exceeded");
        return 65;
    }
    for (index = 7U; index < (size_t)argc; index++) {
        size_t length = strlen(argv[index]);
        if (length >= FIXTURE_MAX_ARG_BYTES ||
            total_arg_bytes > FIXTURE_MAX_ARG_BYTES - length - 1U) {
            fixed_error(status_fd, "argv_bytes_exceeded");
            return 65;
        }
        total_arg_bytes += length + 1U;
    }

    root_fd = open("/", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (root_fd < 0) {
        fixed_error(status_fd, "root_open_failed");
        return 66;
    }
    exec_fd = open_beneath_root(
        root_fd,
        executable,
        O_RDONLY | O_CLOEXEC | O_NOFOLLOW
    );
    cwd_fd = open_beneath_root(
        root_fd,
        cwd,
        O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW
    );
    if (exec_fd < 0 || cwd_fd < 0) {
        fixed_error(status_fd, "path_open_failed");
        return 66;
    }
    if (fstat(exec_fd, &exec_before) < 0 ||
        fstat(cwd_fd, &cwd_before) < 0 ||
        !S_ISREG(exec_before.st_mode) || !S_ISDIR(cwd_before.st_mode)) {
        fixed_error(status_fd, "path_type_rejected");
        return 66;
    }
    if (!exact_elf(exec_fd)) {
        fixed_error(status_fd, "non_elf_rejected");
        return 66;
    }

    if (ready_fd >= 0) {
        if (write(ready_fd, "R", 1) != 1) {
            fixed_error(status_fd, "barrier_ready_failed");
            return 67;
        }
        if (read(release_fd, &release_byte, 1) != 1 || release_byte != 'G') {
            fixed_error(status_fd, "barrier_release_failed");
            return 67;
        }
    }

    exec_check_fd = open_beneath_root(
        root_fd,
        executable,
        O_RDONLY | O_CLOEXEC | O_NOFOLLOW
    );
    cwd_check_fd = open_beneath_root(
        root_fd,
        cwd,
        O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW
    );
    if (exec_check_fd < 0 || cwd_check_fd < 0 ||
        fstat(exec_check_fd, &exec_after) < 0 ||
        fstat(cwd_check_fd, &cwd_after) < 0 ||
        !same_fingerprint(&exec_before, &exec_after) ||
        !same_fingerprint(&cwd_before, &cwd_after)) {
        fixed_error(status_fd, "path_revalidation_failed");
        return 67;
    }

    payload_argv = calloc(payload_argc + 1U, sizeof(char *));
    if (payload_argv == NULL) {
        fixed_error(status_fd, "allocation_failed");
        return 70;
    }
    payload_argv[0] = (char *)executable;
    for (index = 1U; index < payload_argc; index++) {
        payload_argv[index] = argv[index + 6U];
    }
    if (asprintf(&pwd, "PWD=%s", cwd) < 0) {
        fixed_error(status_fd, "allocation_failed");
        return 70;
    }
    payload_env[0] = "LANG=C";
    payload_env[1] = "LC_ALL=C";
    payload_env[2] = "HOME=/nonexistent";
    payload_env[3] = "TMPDIR=/nonexistent";
    payload_env[4] = pwd;
    payload_env[5] = NULL;

    if (fchdir(cwd_fd) < 0) {
        fixed_error(status_fd, "cwd_switch_failed");
        return 67;
    }
    close(exec_check_fd);
    close(cwd_check_fd);
    close(cwd_fd);
    close(root_fd);
    if (ready_fd >= 0) {
        close(ready_fd);
        close(release_fd);
    }
    if (install_exec_and_status_fds(exec_fd, status_fd) < 0) {
        fixed_error(fcntl(4, F_GETFD) >= 0 ? 4 : status_fd, "fd_closure_failed");
        return 67;
    }
    acceptance_length = snprintf(
        acceptance,
        sizeof(acceptance),
        "ACCEPTED exe_dev=%ju exe_ino=%ju cwd_dev=%ju cwd_ino=%ju "
        "path_revalidated=1 entry_inode_pinned=1 entry_bytes_immutable=0 "
        "dependencies=unverified\n",
        (uintmax_t)exec_before.st_dev,
        (uintmax_t)exec_before.st_ino,
        (uintmax_t)cwd_before.st_dev,
        (uintmax_t)cwd_before.st_ino
    );
    if (acceptance_length <= 0 ||
        (size_t)acceptance_length >= sizeof(acceptance) ||
        !write_all(4, acceptance, (size_t)acceptance_length)) {
        return 67;
    }
    syscall(SYS_execveat, 3, "", payload_argv, payload_env, AT_EMPTY_PATH);
    fixed_error(4, errno == ENOEXEC ? "exec_format_rejected" : "execveat_failed");
    return 126;
}

#else

int main(void) {
    (void)fprintf(stderr, "ERROR code=unsupported_platform\n");
    return 125;
}

#endif
