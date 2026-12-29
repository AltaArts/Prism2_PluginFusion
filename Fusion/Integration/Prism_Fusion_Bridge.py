# -*- coding: utf-8 -*-
#
####################################################
#
# PRISM - Pipeline for animation and VFX projects
#
# www.prism-pipeline.com
#
# contact: contact@prism-pipeline.com
#
####################################################
#
#
# Copyright (C) 2016-2023 Richard Frangenberg
# Copyright (C) 2023 Prism Software GmbH
#
# Licensed under GNU LGPL-3.0-or-later
#
# This file is part of Prism.
#
# Prism is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Prism is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with Prism.  If not, see <https://www.gnu.org/licenses/>.
###########################################################################
#
#                BMD Fusion Studio Integration for Prism2
#
#             https://github.com/Animatect/Prism2_PluginFusion
#
#                           Esteban Covo
#                     e.covo@magichammer.com.mx
#                     https://magichammer.com.mx
#
#                           Joshua Breckeen
#                              Alta Arts
#                          josh@alta-arts.com
#
###########################################################################
#
#
#       Launch the Prism host and forward Fusion menu actions to it.
#
#


import ctypes
from ctypes import wintypes
from contextlib import contextmanager
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from typing import Any


CONFIGURED_PRISM_ROOT = r"@PRISM_ROOT@"
CONFIGURED_PLUGIN_ROOT = r"@PLUGIN_ROOT@"
pluginRoot = CONFIGURED_PLUGIN_ROOT
if not pluginRoot or pluginRoot.startswith("@"):
    pluginRoot = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
scriptsDir = os.path.join(pluginRoot, "Scripts")
if scriptsDir not in sys.path:
    sys.path.insert(0, scriptsDir)

from Prism_Fusion_Logger import getLogger

logger = getLogger("BRIDGE")
SESSION_KEY = "Prism.ExternalHost"
LOG_SESSION_KEY = "Prism.LogSession"
MAX_MESSAGE_SIZE = 65536


###################################
########   CONFIGURATION   ########

def getPrismRoot() -> str:
    '''Find the Prism installation, preferring the PRISM_ROOT environment variable.

    Returns:
        str: The existing Prism installation directory.
    '''
    root = os.environ.get("PRISM_ROOT") or CONFIGURED_PRISM_ROOT
    if not root or root.startswith("@") or not os.path.isdir(root):
        raise RuntimeError("The Prism installation directory is not configured: %s" % root)
    return root


def getPrismPython(prismRoot: str) -> str:
    '''Find the newest Python interpreter bundled with Prism.

    Args:
        prismRoot (str): The Prism installation directory.

    Returns:
        str: The path to the bundled Python executable.
    '''
    candidates = []
    for name in os.listdir(prismRoot):
        if not name.startswith("Python") or not name[6:].isdigit():
            continue
        executable = os.path.join(prismRoot, name, "python.exe")
        if os.path.isfile(executable):
            candidates.append((int(name[6:]), executable))

    if not candidates:
        raise RuntimeError("No bundled Prism Python interpreter was found in %s" % prismRoot)
    return max(candidates)[1]


####################################
########   FUSION SESSION   ########

def getFusionPid() -> int:
    '''Identify Fusion whether its Python scripts run in-process or in fuscript.

    Returns:
        int: The Fusion application process ID.
    '''
    if os.path.basename(sys.executable).lower() == "fuscript.exe":
        return os.getppid()
    return os.getpid()


def getFusionSessionId(pid: int) -> str:
    '''Identify a Fusion session using its Windows PID and creation time.

    Args:
        pid (int): The Fusion application process ID.

    Returns:
        str: A session identifier that stays distinct if Windows reuses a PID.
    '''
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.GetProcessTimes.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    kernel.GetProcessTimes.restype = ctypes.c_int
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        created = wintypes.FILETIME()
        exited = wintypes.FILETIME()
        kernelTime = wintypes.FILETIME()
        userTime = wintypes.FILETIME()
        if not kernel.GetProcessTimes(
            handle, ctypes.byref(created), ctypes.byref(exited),
            ctypes.byref(kernelTime), ctypes.byref(userTime),
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        return "%s:%s:%s" % (pid, created.dwHighDateTime, created.dwLowDateTime)
    finally:
        kernel.CloseHandle(handle)


def isProcessRunning(pid: int) -> bool:
    '''Check whether a Windows process is still running.

    Args:
        pid (int): The process ID to check.

    Returns:
        bool: True if the process is running; False if it has exited.
    '''
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    kernel.WaitForSingleObject.restype = ctypes.c_ulong
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.OpenProcess(0x00100000, False, pid)
    if not handle:
        error = ctypes.get_last_error()
        if error == 87:
            return False
        raise ctypes.WinError(error)
    try:
        result = kernel.WaitForSingleObject(handle, 0)
        if result == 0:
            return False
        if result == 258:
            return True
        raise ctypes.WinError(ctypes.get_last_error())
    finally:
        kernel.CloseHandle(handle)


@contextmanager
def hostLock(fusionPid: int) -> Any:
    '''Serialize host startup and restart across Fusion script processes.

    Args:
        fusionPid (int): The Fusion process ID used to name the mutex.
    '''
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel.CreateMutexW.restype = ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    kernel.WaitForSingleObject.restype = ctypes.c_ulong
    kernel.ReleaseMutex.argtypes = [ctypes.c_void_p]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.CreateMutexW(None, False, "Local\\PrismFusionBridge_%s" % fusionPid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    acquired = False
    try:
        result = kernel.WaitForSingleObject(handle, 15000)
        if result not in (0, 0x80):
            if result == 258:
                raise RuntimeError("Timed out waiting for another Prism startup")
            raise ctypes.WinError(ctypes.get_last_error())
        acquired = True
        yield
    finally:
        if acquired:
            kernel.ReleaseMutex(handle)
        kernel.CloseHandle(handle)


####################################
########   HOST COMMANDS    ########

def logSessionStart(fusion: Any):
    '''Write one session marker per Fusion process, even across script processes.

    Args:
        fusion: Fusion scripting object for the current session.
    '''
    pid = getFusionPid()
    session = getFusionSessionId(pid)
    with hostLock(pid):
        if fusion.GetData(LOG_SESSION_KEY) != session:
            logger.debug("\n\n===== New Fusion Session Started =====", fusion_pid=pid)
            fusion.SetData(LOG_SESSION_KEY, session)


def sendAction(session: dict[str, Any], action: str):
    '''Send an action to the host and verify that it acknowledges the request.

    Args:
        session (dict): Host connection data containing the port and token.
        action (str): The command to queue in the Prism process.
    '''
    logger.debug("Sending host action", action=action)
    request = {"token": session["token"], "action": action}
    with socket.create_connection(("127.0.0.1", int(session["port"])), timeout=2) as client:
        client.sendall((json.dumps(request) + "\n").encode("utf-8"))
        with client.makefile("rb") as stream:
            response = stream.readline(MAX_MESSAGE_SIZE + 1)

    if not response or len(response) > MAX_MESSAGE_SIZE:
        raise RuntimeError("The Prism host returned an invalid response")
    result = json.loads(response.decode("utf-8"))
    if not result.get("ok"):
        raise RuntimeError(result.get("error", "The Prism host rejected the request"))


def startHost(fusion: Any, action: str):
    '''Start a Prism process tied to this Fusion session.

    Args:
        fusion: The Fusion scripting object for the current session.
        action (str): The first command to execute after Prism starts.
    '''
    if fusion.UIManager.FindWindows("PrismHolder"):
        raise RuntimeError(
            "The previous in-process Prism integration is still running. "
            "Close and restart Fusion before starting the new integration."
        )
    prismRoot = getPrismRoot()
    python = getPrismPython(prismRoot)
    fusionRoot = fusion.MapPath("Fusion:")
    fusionDll = os.path.join(fusionRoot, "fusionscript.dll")
    if not os.path.isfile(fusionDll):
        raise RuntimeError("Fusion scripting library not found: %s" % fusionDll)

    hostScript = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Prism_Fusion_Host.py")
    if not os.path.isfile(hostScript):
        raise RuntimeError("Prism host script not found: %s" % hostScript)

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]

    #   Publish a token before launch so the host can verify its Fusion connection.
    token = secrets.token_urlsafe(32)
    fusionPid = getFusionPid()
    fusionSession = getFusionSessionId(fusionPid)
    logPath = logger.getLogPath()
    logger.debug("Launching Prism host", fusion_pid=fusionPid, action=action)
    fusion.SetData(SESSION_KEY, {"token": token, "fusionSession": fusionSession})
    args = [
        python, hostScript, "--prism-root", prismRoot, "--fusion-dll", fusionDll,
        "--fusion-pid", str(fusionPid), "--port", str(port),
        "--token", token, "--action", action,
    ]
    try:
        process = subprocess.Popen(
            args, stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        fusion.SetData(SESSION_KEY, None)
        logger.exception("Failed to launch Prism host")
        raise

    fusion.SetData(SESSION_KEY, {
        "token": token, "fusionSession": fusionSession, "port": port, "pid": process.pid, "log": logPath,
    })
    logger.debug("Started external Prism host", host_pid=process.pid, log=logPath)
    print("[Prism] Starting external Prism host. Log: %s" % logPath)


def dispatchAction(fusion: Any, action: str):
    '''Forward an action, starting the Prism host if needed.

    Args:
        fusion: The Fusion scripting object for the current session.
        action (str): The startup or menu command to send.
    '''
    logSessionStart(fusion)
    fusionPid = getFusionPid()
    logger.debug("Dispatching Fusion action", fusion_pid=fusionPid, action=action)
    with hostLock(fusionPid):
        fusionSession = getFusionSessionId(fusionPid)
        session = fusion.GetData(SESSION_KEY)
        #   Fusion persists custom data, so only reuse a host from this process.
        if (isinstance(session, dict) and session.get("fusionSession") == fusionSession
                and session.get("pid") and isProcessRunning(int(session["pid"]))):
            if action == "start":
                logger.debug("Prism host is already running", fusion_pid=fusionPid)
                return
            try:
                sendAction(session, action)
            except (OSError, ValueError, KeyError) as exc:
                logger.warning("Unable to reach Prism host", action=action, error=str(exc))
                raise RuntimeError(
                    "The Prism host is starting or unavailable. Try again; log: %s (%s)"
                    % (session.get("log", "unknown"), exc)
                ) from exc
            return

        startHost(fusion, action)


def resetHost(fusion: Any):
    '''Restart this session's host, or start one if it is not running.

    Args:
        fusion: The Fusion scripting object for the current session.
    '''
    logSessionStart(fusion)
    fusionPid = getFusionPid()
    logger.debug("Resetting Prism host", fusion_pid=fusionPid)
    with hostLock(fusionPid):
        fusionSession = getFusionSessionId(fusionPid)
        session = fusion.GetData(SESSION_KEY)
        if isinstance(session, dict) and session.get("fusionSession") == fusionSession and session.get("pid"):
            pid = int(session["pid"])
            if isProcessRunning(pid):
                sendAction(session, "shutdown")
                deadline = time.monotonic() + 10
                while isProcessRunning(pid) and time.monotonic() < deadline:
                    time.sleep(0.1)
                if isProcessRunning(pid):
                    raise RuntimeError("The Prism host did not shut down; check %s" % session.get("log"))
        startHost(fusion, "start")
