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
#       Run Prism in its own Python process and receive Fusion menu commands.
#
#


import argparse
import ctypes
import importlib.machinery
import importlib.util
import json
import os
import queue
import socket
import sys
import threading
from types import SimpleNamespace
from typing import Any, Callable

####################################################################
#   Must keep this import, even if it seems unused.
#   Fusion's bridge looks up OrderedDict in __main__ to convert Lua
#   ordered() tables, such as those returned by comp.CopySettings().
from collections import OrderedDict  # Looked up by name, not unused
###############################################################

scriptDir = os.path.dirname(os.path.abspath(__file__))
if scriptDir not in sys.path:
    sys.path.insert(0, scriptDir)

from Prism_Fusion_Bridge import getLogger

SESSION_KEY = "Prism.ExternalHost"
MAX_MESSAGE_SIZE = 65536
ACTIONS = {"start", "shutdown", "saveVersion", "saveComment", "projectBrowser", "stateManager", "settings", "executeCode"}
logger = getLogger("HOST")


###################################
########   CONFIGURATION   ########

def parseArgs() -> argparse.Namespace:
    '''Read the launch parameters supplied by the Fusion-side bridge.

    Returns:
        argparse.Namespace: Paths, Fusion session details, and the initial action.
    '''
    parser = argparse.ArgumentParser()
    parser.add_argument("--prism-root", required=True)
    parser.add_argument("--fusion-dll", required=True)
    parser.add_argument("--fusion-pid", type=int, required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--token", required=True)
    parser.add_argument("--action", required=True, choices=sorted(ACTIONS))
    return parser.parse_args()


def configureEnvironment(prismRoot: str) -> list[Any]:
    '''Configure Prism's Python and Qt paths for the external process.

    Args:
        prismRoot (str): The Prism installation directory.

    Returns:
        list: DLL directory handles that must remain alive while Prism runs.
    '''
    pythonLibs = os.path.join(prismRoot, "PythonLibs", "Python3")
    pyside = os.path.join(pythonLibs, "PySide")
    dllDirs = [os.path.join(pyside, "shiboken6"), os.path.join(pyside, "PySide6"), pyside]
    sys.path.insert(0, os.path.join(prismRoot, "Scripts"))
    sys.path.insert(0, pyside)
    sys.path.append(pythonLibs)
    sys.path.append(prismRoot)
    os.environ["PATH"] = os.pathsep.join(dllDirs + [pythonLibs, os.environ.get("PATH", "")])
    os.environ.setdefault("QT_API", "pyside6")
    return [os.add_dll_directory(path) for path in dllDirs if os.path.isdir(path)]


def connectFusion(dllPath: str, token: str) -> Any:
    '''Connect to Fusion and verify that the bridge reached the intended session.

    Args:
        dllPath (str): Path to Fusion's native scripting library.
        token (str): Session token published by the Fusion-side bridge.

    Returns:
        The verified Fusion scripting object.
    '''
    loader = importlib.machinery.ExtensionFileLoader("fusionscript", dllPath)
    spec = importlib.util.spec_from_file_location("fusionscript", dllPath, loader=loader)
    if spec is None:
        raise RuntimeError("Unable to load Fusion scripting library: %s" % dllPath)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    fusion = module.scriptapp("Fusion")
    if not fusion:
        raise RuntimeError("Could not connect to Fusion")
    session = fusion.GetData(SESSION_KEY)
    if not isinstance(session, dict) or session.get("token") != token:
        raise RuntimeError("Fusion scripting connected to a different session")

    originalScriptapp = module.scriptapp

    def scriptapp(name: str, *args: list[Any], **kwargs: dict[str, Any]) -> Any:
        '''Reuse the verified Fusion connection when the plugin requests it.

        Args:
            name (str): Name of the requested Blackmagic application.
            *args: Additional arguments forwarded to the native bridge.
            **kwargs: Additional keyword arguments forwarded to the bridge.

        Returns:
            The requested application scripting object.
        '''
        if name == "Fusion" and not args and not kwargs:
            return fusion
        return originalScriptapp(name, *args, **kwargs)

    module.scriptapp = scriptapp
    sys.modules["BlackmagicFusion"] = module
    return fusion


####################################
########   COMMAND SERVER   ########

class CommandServer:
    '''Receive authenticated Fusion actions without blocking the Qt event loop.

    Args:
    ------
    - port (int): Local TCP port to listen on.
    - token (str): Session token required for incoming commands.
    - actions (queue.Queue): Queue used to pass commands to the Qt thread.

    API:
    ------
    - start(): Start receiving commands.
    - close(): Stop the listener and wait for its thread.
    '''

    def __init__(self, port: int, token: str, actions: queue.Queue):
        '''Create a listener for the supplied session and action queue.

        Args:
            port (int): Local TCP port to listen on.
            token (str): Token used to authenticate requests.
            actions (queue.Queue): Queue that receives validated actions.
        '''
        self.token = token
        self.actions = actions
        self.shutdown = threading.Event()
        self.ready = threading.Event()
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.bind(("127.0.0.1", port))
        self.socket.listen(5)
        self.socket.settimeout(0.5)
        self.thread = threading.Thread(target=self.run, name="FusionPrismCommands", daemon=True)

    def start(self):
        '''Start the command listener thread.'''
        self.thread.start()

    def close(self):
        '''Stop the listener and wait briefly for its thread to exit.'''
        self.shutdown.set()
        self.socket.close()
        self.thread.join(timeout=2)

    def run(self):
        '''Validate and queue incoming commands until the listener stops.'''
        while not self.shutdown.is_set():
            try:
                client, _ = self.socket.accept()
            except socket.timeout:
                continue
            except OSError:
                if not self.shutdown.is_set():
                    logger.exception("Command listener failed")
                break

            with client:
                client.settimeout(2)
                try:
                    with client.makefile("rb") as stream:
                        raw = stream.readline(MAX_MESSAGE_SIZE + 1)
                    if not raw or len(raw) > MAX_MESSAGE_SIZE or not raw.endswith(b"\n"):
                        raise ValueError("Invalid command size")
                    request = json.loads(raw.decode("utf-8"))
                    if not isinstance(request, dict) or request.get("token") != self.token:
                        raise ValueError("Invalid session token")
                    action = request.get("action")
                    if not isinstance(action, str) or action not in ACTIONS:
                        raise ValueError("Unknown action")
                    #   Execute Prism and Qt work only on the main thread.
                    self.actions.put(action)
                    response = {"ok": True, "ready": self.ready.is_set()}
                except (ValueError, UnicodeError, OSError) as exc:
                    logger.warning("Rejected Fusion command: %s", exc)
                    response = {"ok": False, "error": str(exc)}
                try:
                    client.sendall((json.dumps(response) + "\n").encode("utf-8"))
                except OSError:
                    logger.exception("Failed to acknowledge Fusion command")


#################################
########   PRISM HOST   #########

class PrismHost:
    '''Own the Prism core, command listener, and Fusion lifetime monitor.

    Args:
    ------
    - args (argparse.Namespace): Launch parameters from the Fusion bridge.

    API:
    ------
    - run(): Initialize Prism and process commands until Fusion exits.
    '''

    def __init__(self, args: argparse.Namespace):
        '''Prepare the initial action, command server, and Prism environment.

        Args:
            args (argparse.Namespace): Parsed host launch parameters.
        '''
        self.args = args
        self.actions = queue.Queue()
        self.actions.put(args.action)
        self.server = CommandServer(args.port, args.token, self.actions)
        self.fusion = None
        self.core = None
        self.processHandle = None
        self.dllHandles = configureEnvironment(args.prism_root)

    def run(self) -> int:
        '''Initialize Prism and process commands until Fusion exits.

        Returns:
            int: The Qt event loop's exit code.
        '''
        from qtpy.QtCore import QTimer
        from qtpy.QtWidgets import QApplication

        self.app = QApplication.instance() or QApplication(sys.argv[:1])
        self.app.setQuitOnLastWindowClosed(False)
        self.server.start()
        try:
            self.fusion = connectFusion(self.args.fusion_dll, self.args.token)
            self.openParentProcess()

            import PrismCore
            self.core = PrismCore.create(app="Fusion", prismArgs=["noProjectBrowser", "splash"])
            if not self.core or not self.core.getPlugin("Fusion"):
                raise RuntimeError("Failed to initialize the Prism Fusion plugin")

            self.timer = QTimer()
            self.timer.timeout.connect(self.processEvents)
            self.timer.start(250)
            self.server.ready.set()
            logger.info("Prism Fusion host started")
            return self.app.exec_()
        finally:
            self.server.close()
            if self.processHandle:
                ctypes.windll.kernel32.CloseHandle(self.processHandle)

    def openParentProcess(self):
        '''Open a Windows handle used to detect the original Fusion process exiting.'''
        kernel = ctypes.windll.kernel32
        kernel.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        kernel.OpenProcess.restype = ctypes.c_void_p
        kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        kernel.WaitForSingleObject.restype = ctypes.c_ulong
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        self.processHandle = kernel.OpenProcess(0x00100000, False, self.args.fusion_pid)
        if not self.processHandle:
            raise ctypes.WinError()

    def processEvents(self):
        '''Handle queued actions on the Qt thread and monitor Fusion's lifetime.'''
        result = ctypes.windll.kernel32.WaitForSingleObject(self.processHandle, 0)
        if result == 0:
            logger.info("Fusion exited; shutting down Prism")
            self.app.quit()
            return
        if result != 258:
            logger.error("Could not monitor Fusion process: %s", ctypes.get_last_error())
            self.app.quit()
            return

        while True:
            try:
                action = self.actions.get_nowait()
            except queue.Empty:
                break
            try:
                session = self.fusion.GetData(SESSION_KEY)
                if not isinstance(session, dict) or session.get("token") != self.args.token:
                    raise RuntimeError("Fusion session changed; refusing to run the command")
                logger.info("Executing Fusion menu action %s", action)
                self.executeAction(action)
                if action == "shutdown":
                    break
            except Exception:
                logger.exception("Failed to execute Fusion menu action %s", action)
                self.core.popup("The Fusion Prism action failed. Check the Fusion Prism host log.")

    def executeAction(self, action: str):
        '''Execute a Fusion menu action using the existing Prism callbacks.

        Args:
            action (str): The validated command received from Fusion.
        '''
        if action == "start":
            return
        if action == "shutdown":
            self.app.quit()
            return
        if action in ("saveVersion", "saveComment"):
            if not self.core.fileInPipeline():
                self.core.popup("File is not in project.")
                self.openWindow(
                    lambda: self.core.callback(name="onProjectBrowserCalled", args=[None]),
                    self.core.projectBrowser,
                )
            elif action == "saveVersion":
                self.core.saveScene()
            else:
                self.core.saveWithComment()
        elif action == "projectBrowser":
            self.openWindow(
                lambda: self.core.callback(name="onProjectBrowserCalled", args=[None]),
                self.core.projectBrowser,
            )
        elif action == "stateManager":
            self.openWindow(self.core.appPlugin.prepareStateManager, self.core.stateManager)
        elif action == "settings":
            self.core.prismSettings()
        elif action == "executeCode":
            self.executeDeveloperCode()

    def openWindow(self, prepare: Callable, opener: Callable):
        '''Open a Prism window with startup feedback from the Fusion plugin.

        Args:
            prepare (Callable): Prepare the window and show startup feedback.
            opener (Callable): Prism function that opens the window.
        '''
        try:
            prepare()
            opener()
        finally:
            #   Prism can return early without showing the window.
            self.core.appPlugin.closeWaitPopup()

    def executeDeveloperCode(self):
        '''Run code from the current composition when developer tools are installed.'''
        if not os.path.isfile(os.path.join(os.path.dirname(__file__), "pdmExecuteCode.py")):
            raise RuntimeError("The Fusion developer tools are not installed")
        comp = self.fusion.GetCurrentComp()
        if not comp:
            raise RuntimeError("A Fusion composition is required to run developer code")
        code = comp.GetData("cmd")
        if not isinstance(code, str):
            raise ValueError("Developer code must be a string")
        from qtpy import QtWidgets
        namespace = {
            "self": self,
            "fusion": self.fusion,
            "comp": comp,
            "pcore": self.core,
            "global_Prism": SimpleNamespace(pcore=self.core),
            "QtWidgets": QtWidgets,
            "sys": sys,
        }
        exec(compile(code, "<Fusion Prism developer code>", "exec"), namespace, namespace)


def main() -> int:
    '''Start the host and report startup failures to its log.

    Returns:
        int: The host exit code, or 1 when initialization fails.
    '''
    logger.ensureLogFile()
    sys.stdout = logger.getStream()
    sys.stderr = logger.getStream()
    logger.debug("Configured Prism host logging", log=logger.getLogPath())
    try:
        return PrismHost(parseArgs()).run()
    except Exception:
        logger.exception("Prism Fusion host failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
