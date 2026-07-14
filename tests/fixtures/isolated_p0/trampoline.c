#define _GNU_SOURCE

#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <unistd.h>

#if defined(__linux__)

#include <linux/close_range.h>

#ifndef AT_EMPTY_PATH
#define AT_EMPTY_PATH 0x1000
#endif

#define READY_MAGIC UINT64_C(0x4252414e45523031)
#define RELEASE_MAGIC UINT64_C(0x4252414e45524c31)
#define FIXED_NONCE UINT64_C(0xb8176a4cd3320ef1)

struct ready_message {
    uint64_t magic;
    uint64_t nonce;
    int64_t pid;
};

struct release_message {
    uint64_t magic;
    uint64_t nonce;
};

static int send_ready_with_pidfd(int socket_fd) {
    struct ready_message ready = {
        .magic = READY_MAGIC,
        .nonce = FIXED_NONCE,
        .pid = (int64_t)getpid(),
    };
    struct msghdr header;
    struct iovec vector;
    unsigned char control[CMSG_SPACE(sizeof(int))];
    struct cmsghdr *control_header;
    int pidfd = (int)syscall(SYS_pidfd_open, getpid(), 0U);
    ssize_t sent;

    if (pidfd < 0) {
        return -1;
    }
    memset(&header, 0, sizeof(header));
    memset(control, 0, sizeof(control));
    vector.iov_base = &ready;
    vector.iov_len = sizeof(ready);
    header.msg_iov = &vector;
    header.msg_iovlen = 1;
    header.msg_control = control;
    header.msg_controllen = sizeof(control);
    control_header = CMSG_FIRSTHDR(&header);
    control_header->cmsg_level = SOL_SOCKET;
    control_header->cmsg_type = SCM_RIGHTS;
    control_header->cmsg_len = CMSG_LEN(sizeof(int));
    memcpy(CMSG_DATA(control_header), &pidfd, sizeof(pidfd));
    header.msg_controllen = sizeof(control);
    sent = sendmsg(socket_fd, &header, MSG_NOSIGNAL);
    close(pidfd);
    return sent == (ssize_t)sizeof(ready) ? 0 : -1;
}

int main(void) {
    struct pollfd wait_for_release = {.fd = 3, .events = POLLIN | POLLHUP};
    struct release_message release;
    char extra;
    char *marker_argv[] = {(char *)"p0-fixed-marker", NULL};
    char *marker_env[] = {NULL};
    ssize_t count;

    if (send_ready_with_pidfd(3) < 0 || poll(&wait_for_release, 1, 1000) != 1) {
        return 10;
    }
    count = recv(3, &release, sizeof(release), 0);
    if (count != (ssize_t)sizeof(release) || release.magic != RELEASE_MAGIC ||
        release.nonce != FIXED_NONCE) {
        return 11;
    }
    count = recv(3, &extra, 1, 0);
    if (count != 0) {
        return 12;
    }
    close(3);
    if (dup3(5, 3, 0) < 0 || fcntl(4, F_SETFD, FD_CLOEXEC) < 0 ||
        syscall(SYS_close_range, 5U, ~0U, 0U) < 0) {
        return 13;
    }
    syscall(SYS_execveat, 4, "", marker_argv, marker_env, AT_EMPTY_PATH);
    return 14;
}

#else

int main(void) {
    return 125;
}

#endif
