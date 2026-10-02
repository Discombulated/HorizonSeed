"""Socket guard inherited by Python subprocesses during offline checks.

This prevents ordinary Python socket connections, not arbitrary native-code
network access. Do not use it as a security sandbox for untrusted programs.
"""
import os
import socket
import sys

def forbidden(*args, **kwargs):
    raise RuntimeError("Network disabled for HorizonSeed offline verification")

socket.socket.connect = forbidden
socket.socket.connect_ex = forbidden
socket.create_connection = forbidden
socket.getaddrinfo = forbidden
os.environ.pop("NVIDIA_API_KEY", None)
os.environ.pop("OPENAI_API_KEY", None)
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
sys.modules['sentence_transformers'] = None
