#define _GNU_SOURCE

#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <sched.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#if defined(__linux__)

#include <sys/prctl.h>

#ifndef MFD_ALLOW_SEALING
#define MFD_ALLOW_SEALING 0x0002U
#endif

#define PROVIDER_UID ((uid_t)61231)
#define SERVICE_UID ((uid_t)61232)
#define FIXTURE_MAGIC UINT64_C(0x4252414e45503041)
#define FIXTURE_PLAN "fixture-only-exact-plan-v1"

struct admission_message {
    uint64_t magic;
    uint32_t plan_length;
    unsigned char plan_bytes[sizeof(FIXTURE_PLAN)];
};

static int drop_identity(uid_t uid) {
    if (setgroups(0, NULL) < 0 || setresgid(uid, uid, uid) < 0 ||
        setresuid(uid, uid, uid) < 0 ||
        prctl(PR_SET_NO_NEW_PRIVS, 1L, 0L, 0L, 0L) < 0 ||
        prctl(PR_SET_DUMPABLE, 0L, 0L, 0L, 0L) < 0) {
        return -1;
    }
    return 0;
}

static int provider_process(int socket_fd, int plan_fd) {
    struct admission_message message = {
        .magic = FIXTURE_MAGIC,
        .plan_length = (uint32_t)sizeof(FIXTURE_PLAN),
    };

    if (drop_identity(PROVIDER_UID) < 0) {
        return 10;
    }
    if (pread(plan_fd, message.plan_bytes, sizeof(message.plan_bytes), 0) !=
        (ssize_t)sizeof(message.plan_bytes)) {
        return 11;
    }
    close(plan_fd);
    if (send(socket_fd, &message, sizeof(message), MSG_NOSIGNAL) !=
        (ssize_t)sizeof(message)) {
        return 12;
    }
    close(socket_fd);
    return 0;
}

static int service_process(int socket_fd, int plan_fd) {
    struct admission_message message;
    struct msghdr header;
    struct iovec vector;
    unsigned char control[CMSG_SPACE(sizeof(struct ucred))];
    struct cmsghdr *control_header;
    struct ucred credentials = {0};
    int pass_credentials = 1;
    int seals;
    unsigned char plan[sizeof(FIXTURE_PLAN)];
    ssize_t count;

    if (drop_identity(SERVICE_UID) < 0) {
        return 20;
    }
    if (setsockopt(
            socket_fd,
            SOL_SOCKET,
            SO_PASSCRED,
            &pass_credentials,
            sizeof(pass_credentials)
        ) < 0) {
        return 21;
    }
    seals = fcntl(plan_fd, F_GET_SEALS);
    if (seals < 0 ||
        (seals & (F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL)) !=
            (F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL) ||
        pread(plan_fd, plan, sizeof(plan), 0) != (ssize_t)sizeof(plan)) {
        return 22;
    }
    close(plan_fd);

    memset(&header, 0, sizeof(header));
    memset(control, 0, sizeof(control));
    vector.iov_base = &message;
    vector.iov_len = sizeof(message);
    header.msg_iov = &vector;
    header.msg_iovlen = 1;
    header.msg_control = control;
    header.msg_controllen = sizeof(control);
    count = recvmsg(socket_fd, &header, 0);
    if (count != (ssize_t)sizeof(message) || header.msg_flags != 0) {
        return 23;
    }
    control_header = CMSG_FIRSTHDR(&header);
    if (control_header == NULL || control_header->cmsg_level != SOL_SOCKET ||
        control_header->cmsg_type != SCM_CREDENTIALS ||
        control_header->cmsg_len != CMSG_LEN(sizeof(struct ucred))) {
        return 24;
    }
    memcpy(&credentials, CMSG_DATA(control_header), sizeof(credentials));
    if (credentials.uid != PROVIDER_UID || message.magic != FIXTURE_MAGIC ||
        message.plan_length != (uint32_t)sizeof(plan) ||
        memcmp(message.plan_bytes, plan, sizeof(plan)) != 0) {
        return 25;
    }
    if (recv(socket_fd, &message, sizeof(message), 0) != 0) {
        return 26;
    }
    close(socket_fd);
    return 0;
}

int main(void) {
    static const char plan[] = FIXTURE_PLAN;
    int sockets[2];
    int plan_fd;
    pid_t provider;
    pid_t service;
    int provider_status;
    int service_status;
    int pass_credentials = 1;

    if (geteuid() != 0) {
        (void)puts(
            "{\"probe\":\"ISO-D01-admission-primitive\","
            "\"status\":\"UNAVAILABLE\",\"reason\":\"root_fixture_required\"}"
        );
        return 125;
    }
    plan_fd = memfd_create("brane-p0-plan", MFD_CLOEXEC | MFD_ALLOW_SEALING);
    if (plan_fd < 0 || write(plan_fd, plan, sizeof(plan)) != (ssize_t)sizeof(plan) ||
        fcntl(
            plan_fd,
            F_ADD_SEALS,
            F_SEAL_WRITE | F_SEAL_GROW | F_SEAL_SHRINK | F_SEAL_SEAL
        ) < 0 ||
        socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, sockets) < 0 ||
        setsockopt(
            sockets[1],
            SOL_SOCKET,
            SO_PASSCRED,
            &pass_credentials,
            sizeof(pass_credentials)
        ) < 0) {
        (void)puts(
            "{\"probe\":\"ISO-D01-admission-primitive\","
            "\"status\":\"FAIL\",\"reason\":\"setup_failed\"}"
        );
        return 1;
    }

    service = fork();
    if (service == 0) {
        close(sockets[0]);
        _exit(service_process(sockets[1], plan_fd));
    }
    provider = fork();
    if (provider == 0) {
        close(sockets[1]);
        _exit(provider_process(sockets[0], plan_fd));
    }
    close(sockets[0]);
    close(sockets[1]);
    close(plan_fd);
    if (service < 0 || provider < 0 || waitpid(service, &service_status, 0) < 0 ||
        waitpid(provider, &provider_status, 0) < 0 ||
        !WIFEXITED(service_status) || WEXITSTATUS(service_status) != 0 ||
        !WIFEXITED(provider_status) || WEXITSTATUS(provider_status) != 0) {
        (void)puts(
            "{\"probe\":\"ISO-D01-admission-primitive\","
            "\"status\":\"FAIL\",\"reason\":\"oracle_failed\"}"
        );
        return 1;
    }
    (void)puts(
        "{\"probe\":\"ISO-D01-admission-primitive\","
        "\"status\":\"PRIMITIVE_PASS\","
        "\"remaining_gap\":\"host_to_long_lived_owner_delivery_unproven\"}"
    );
    return 0;
}

#else

int main(void) {
    (void)puts(
        "{\"probe\":\"ISO-D01-admission-primitive\","
        "\"status\":\"UNAVAILABLE\",\"reason\":\"unsupported_platform\"}"
    );
    return 125;
}

#endif
