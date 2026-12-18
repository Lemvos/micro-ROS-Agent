# Copyright 2026 Lemvos GmbH
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Checks that an installed Agent keeps answering after messages of any length.

Usage, after sourcing the ROS setup file: test_message_handling.py <micro_ros_agent program>
"""

import socket
import subprocess
import sys
import time
import unittest

PORT = 38027
CLIENT_KEY = b'\xaa\xbb\xcc\xdd'
# With a session id from 128 on, a message carries no client key.
SESSIONS = {'with client key': 0x01, 'without client key': 0x81}
PROGRAM = ''


class MessageHandlingTest(unittest.TestCase):
    """Talks to the Agent over UDP, as a micro-ROS board does over its transport."""

    def setUp(self):
        self.agent = subprocess.Popen(
            [PROGRAM, 'udp4', '--port', str(PORT)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.agent.wait)
        self.addCleanup(self.agent.kill)
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(self.socket.close)
        self.socket.connect(('127.0.0.1', PORT))
        self.socket.settimeout(0.5)

    def opens_session(self, session, timeout_s):
        """Return whether the Agent answers a request for a session in time."""
        request = (
            b'\0\0\0\0' + CLIENT_KEY + b'\x00\x01\x10\x00' + b'XRCE' + b'\x01\x00\x0f\x0f'
            + CLIENT_KEY + bytes([session]) + b'\x00\x00\x02')
        end = time.monotonic() + timeout_s
        while time.monotonic() < end and self.agent.poll() is None:
            try:
                self.socket.send(request)
                return len(self.socket.recv(512)) > 0
            except ConnectionRefusedError:
                time.sleep(0.1)
            except socket.timeout:
                pass
        return False

    def check(self, session, length):
        self.assertTrue(self.opens_session(session, 10), 'the Agent did not start')
        key = CLIENT_KEY if session < 128 else b''
        self.socket.send(
            bytes([session]) + b'\0\0\0' + key + b'\x07\x01' + length.to_bytes(2, 'little')
            + bytes(length))
        self.assertTrue(self.opens_session(session, 3), 'the Agent no longer answers')
        self.assertIsNone(self.agent.poll(), 'the Agent ended')


def add_cases():
    """Add one test per kind of session and data length in bytes."""
    for name, session in SESSIONS.items():
        for length in range(9):
            test = f'test_{length}_bytes_{name.replace(" ", "_")}'
            setattr(
                MessageHandlingTest, test,
                lambda self, s=session, n=length: self.check(s, n))


if __name__ == '__main__':
    PROGRAM = sys.argv.pop(1)
    add_cases()
    unittest.main()
