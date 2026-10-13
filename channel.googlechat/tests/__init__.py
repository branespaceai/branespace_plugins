"""Tests for the Google Chat channel. No test may reach the network.

A background puller can outlive the test that patched its transport, so every
outbound connection and name lookup is refused here, before any test runs.
"""

import socket


def _refused(*args, **kwargs):
    raise OSError("network access is disabled in these tests")


socket.getaddrinfo = _refused
socket.socket.connect = _refused
socket.socket.connect_ex = _refused
