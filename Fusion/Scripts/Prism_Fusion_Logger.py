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
#       Write Fusion integration logs safely from multiple processes.
#
#


import os
import datetime
import threading
import traceback
from contextlib import contextmanager
from typing import Any


PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_FILENAME = "Prism_Fusion_Log.log"
LOG_MAX_BYTES = 128000
_threadLock = threading.RLock()


def getLogPath() -> str:
    '''Gets thecurrent log path in the Fusion plugin directory.
    
    Returns:
        str: The full path to the current log file.
    '''

    return os.path.join(PLUGIN_ROOT, "Log", LOG_FILENAME)


def getBackupLogPath() -> str:
    '''Return the path used for the previous rotated log.
    
    Returns:
        str: The full path to the previous rotated log file.
    '''

    name, extension = os.path.splitext(LOG_FILENAME)
    return os.path.join(PLUGIN_ROOT, "Log", f"{name}_old{extension}")


@contextmanager
def _logLock():
    '''Keep rotation and appends exclusive across threads and processes.
    
    Yields:
        None: The lock is held for the duration of the context.
    '''

    with _threadLock:
        os.makedirs(os.path.dirname(getLogPath()), exist_ok=True)
        fd = os.open(getLogPath() + ".lock", os.O_CREAT | os.O_RDWR, 0o666)
        try:
            if os.fstat(fd).st_size == 0:
                os.write(fd, b"\0")
            os.lseek(fd, 0, os.SEEK_SET)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                yield
            finally:
                if os.name == "nt":
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def _appendLogText(text: str):
    '''Rotate and append text while holding the shared lock.
    
    Args:
        text (str): The text to append to the log.
    '''

    data = text.encode("utf-8", errors="replace")
    try:
        with _logLock():
            path = getLogPath()
            try:
                currentSize = os.path.getsize(path)
            except FileNotFoundError:
                currentSize = 0
            if data and currentSize and currentSize + len(data) >= LOG_MAX_BYTES:
                try:
                    os.replace(path, getBackupLogPath())
                except OSError:
                    pass    #   Another process has the log open, so rotate later
            with open(path, "ab") as handle:
                handle.write(data)
    except OSError:
        pass    #   Logging must never break the operation being logged


class _LogStream:
    '''Send host stdout or stderr to the rotating log.'''

    encoding = "utf-8"

    def write(self, data: str) -> int:
        '''Append text and return its character count.
        
        Args:
            data (str): The text to append to the log.

        Returns:
            int: The number of characters appended.
        '''

        if not data:
            return 0
        
        text = str(data)
        _appendLogText(text)

        return len(text)


    def flush(self):
        '''The log is flushed when each write closes the file.'''


    def isatty(self) -> bool:
        '''Report that the stream is not a terminal.
        
        Returns:
            bool: Always False.
        '''
        return False


class _Logger:
    '''Write timestamped messages for a Fusion integration component.
    
    Args:
        source (str): The source or component name for the logger.
    '''

    def __init__(self, source: str):
        self.source = source


    def _write(self, message: str, args: list[Any], fields: Any, warning: bool=False):
        '''Write a log message with optional formatting and fields.

        Args:
            message (str): The message template.
            args (list[Any]): Positional arguments for the message template.
            fields (Any): Additional key-value fields to include in the log.
            warning (bool, optional): Whether this is a warning message. Defaults to False.
        '''

        text = str(message)
        if args:
            text = text % args

        if warning and not text.startswith(("ERROR:", "WARNING:")):
            text = "WARNING: " + text

        details = " ".join(f"{key}={value!r}" for key, value in fields.items())
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{timestamp}] [{self.source}] {text}"

        if details:
            line += f" | {details}"

        _appendLogText(line + "\n")


    def debug(self, message: str, *args: list[Any], **fields: Any):
        '''Write a debug message.
        
        Args:
            message (str): The message template.
            args (list[Any]): Positional arguments for the message template.
            fields (Any): Additional key-value fields to include in the log.
        '''
        self._write(message, args, fields)


    def info(self, message: str, *args: list[Any], **fields: Any):
        '''Write an informational message.

        Args:
            message (str): The message template.
            args (list[Any]): Positional arguments for the message template.
            fields (Any): Additional key-value fields to include in the log.
        '''
        self._write(message, args, fields)


    def warning(self, message: str, *args: list[Any], **fields: Any):
        '''Write a warning message.

        Args:
            message (str): The message template.
            args (list[Any]): Positional arguments for the message template.
            fields (Any): Additional key-value fields to include in the log.
        '''
        self._write(message, args, fields, warning=True)


    def error(self, message: str, *args: list[Any], **fields: Any):
        '''Write an error message.

        Args:
            message (str): The message template.
            args (list[Any]): Positional arguments for the message template.
            fields (Any): Additional key-value fields to include in the log.
        '''
        self._write(message, args, fields, warning=True)


    def exception(self, message: str, *args: list[Any], **fields: Any):
        '''Write an error and the current exception traceback.

        Args:
            message (str): The message template.
            args (list[Any]): Positional arguments for the message template.
            fields (Any): Additional key-value fields to include in the log.
        '''
        text = str(message) % args if args else str(message)
        self._write(text + "\n" + traceback.format_exc().rstrip(), (), fields, warning=True)


    def ensureLogFile(self):
        '''Create the log directory and file if needed.'''
        _appendLogText("")


    def getLogPath(self) -> Any:
        '''Return the current log path.
        
        Returns:
            Any: The current log path.
        '''
        return getLogPath()
    

    def getBackupLogPath(self) -> Any:
        '''Return the previous rotated log path.

        Returns:
            Any: The previous rotated log path.
        '''
        return getBackupLogPath()
    

    def getStream(self) -> Any:
        '''Return a file-like stream for redirected host output.

        Returns:
            Any: A file-like stream for redirected host output.
        '''
        return _LogStream()


def getLogger(source: str) -> _Logger:
    '''Return a logger for a component name.

    Args:
        source (str): The component name.

    Returns:
        _Logger: A logger instance for the specified component.
    '''
    return _Logger(source)
