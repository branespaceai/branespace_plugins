#define _GNU_SOURCE

#include <errno.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#if defined(__linux__)

#include <sys/prctl.h>

static int notify_manager(const char *message) {
    const char *address = getenv("NOTIFY_SOCKET");
    struct sockaddr_un socket_address;
    int fd;
    size_t length;
    ssize_t sent;

    if (address == NULL || *address == '\0') {
        return -1;
    }
    memset(&socket_address, 0, sizeof(socket_address));
    socket_address.sun_family = AF_UNIX;
    length = strlen(address);
    if (length >= sizeof(socket_address.sun_path)) {
        return -1;
    }
    memcpy(socket_address.sun_path, address, length + 1U);
    if (socket_address.sun_path[0] == '@') {
        socket_address.sun_path[0] = '\0';
    }
    fd = socket(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0);
    if (fd < 0) {
        return -1;
    }
    sent = sendto(
        fd,
        message,
        strlen(message),
        MSG_NOSIGNAL,
        (struct sockaddr *)&socket_address,
        (socklen_t)(offsetof(struct sockaddr_un, sun_path) + length)
    );
    close(fd);
    return sent == (ssize_t)strlen(message) ? 0 : -1;
}

static void fixed_descendant(const char *name, bool stop_self) {
    (void)prctl(PR_SET_NAME, name, 0L, 0L, 0L);
    if (setsid() < 0 && errno != EPERM) {
        _exit(20);
    }
    if (stop_self) {
        raise(SIGSTOP);
    }
    for (;;) {
        pause();
    }
}

int main(void) {
    const char *mode = getenv("BRANE_P0_LIFECYCLE_MODE");
    pid_t tree_child;
    pid_t capture_child;
    int tree_ready[2];
    char ready_byte = '\0';
    struct timespec heartbeat = {.tv_sec = 0, .tv_nsec = 200000000L};
    unsigned int iteration = 0;

    if (mode == NULL ||
        (strcmp(mode, "healthy") != 0 && strcmp(mode, "owner-exit") != 0 &&
         strcmp(mode, "owner-stop") != 0 && strcmp(mode, "main-deadlock") != 0 &&
         strcmp(mode, "capture-stop") != 0)) {
        return 64;
    }
    if (prctl(PR_SET_DUMPABLE, 0L, 0L, 0L, 0L) < 0) {
        return 65;
    }
    if (pipe(tree_ready) < 0) {
        return 66;
    }
    tree_child = fork();
    if (tree_child == 0) {
        close(tree_ready[0]);
        pid_t grandchild = fork();
        if (grandchild == 0) {
            if (write(tree_ready[1], "G", 1) != 1) {
                _exit(21);
            }
            close(tree_ready[1]);
            fixed_descendant("p0-tree-grand", false);
        }
        close(tree_ready[1]);
        fixed_descendant("p0-tree-child", false);
    }
    close(tree_ready[1]);
    capture_child = fork();
    if (capture_child == 0) {
        fixed_descendant(
            "p0-capture-stub",
            strcmp(mode, "capture-stop") == 0
        );
    }
    if (tree_child < 0 || read(tree_ready[0], &ready_byte, 1) != 1 ||
        ready_byte != 'G' || capture_child < 0 ||
        notify_manager("READY=1\nSTATUS=fixture lifecycle owner ready") < 0) {
        close(tree_ready[0]);
        return 66;
    }
    close(tree_ready[0]);
    if (strcmp(mode, "owner-exit") == 0) {
        return 77;
    }
    if (strcmp(mode, "owner-stop") == 0) {
        raise(SIGSTOP);
    }
    if (strcmp(mode, "main-deadlock") == 0 || strcmp(mode, "capture-stop") == 0) {
        for (;;) {
            pause();
        }
    }
    for (;;) {
        if (notify_manager("WATCHDOG=1") < 0) {
            return 78;
        }
        if (nanosleep(&heartbeat, NULL) < 0 && errno != EINTR) {
            return 79;
        }
        iteration++;
        if (iteration == 25U && strcmp(mode, "healthy") == 0) {
            return 77;
        }
    }
}

#else

int main(void) {
    return 125;
}

#endif
