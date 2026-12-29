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
#       Show a startup prompt in Fusion and start Prism if accepted.
#
#


import ctypes
import time

import Prism_Fusion_Bridge as Bridge

logger = Bridge.getLogger("STARTUP PROMPT")


def makeStartupDialog():
    '''Show Fusion's startup prompt and start Prism when requested.'''

    # Match the original prompt's startup delay before creating Fusion UI.
    time.sleep(1)
    ui = fu.UIManager
    dispatcher = bmd.UIDispatcher(ui)
    user32 = ctypes.windll.user32
    x = (user32.GetSystemMetrics(0) - 300) // 2
    y = user32.GetSystemMetrics(1) // 2
    dialog = dispatcher.AddWindow(
        {"WindowTitle": "Start Prism", "ID": "prismstart", "Geometry": [x, y, 300, 80], "Spacing": 0},
        [ui.VGroup({"Spacing": 0}, [
            ui.Label({
                "Text": "Start Prism for this Fusion session?",
                "Alignment": {"AlignHCenter": True, "AlignVCenter": True},
                "WordWrap": True,
            }),
            ui.HGroup({}, [
                ui.Button({"ID": "start", "Text": "Start Prism"}),
                ui.Button({"ID": "cancel", "Text": "Cancel"}),
            ]),
        ])],
    )
    accepted = False

    def close(event: object):
        '''Close the prompt without starting Prism.

        Args:
            event: Fusion's window-close or cancel-button event.
        '''
        dispatcher.ExitLoop()

    def start(event: object):
        '''Accept the prompt and finish its event loop.

        Args:
            event: Fusion's button-click event.
        '''
        nonlocal accepted
        accepted = True
        dispatcher.ExitLoop()

    dialog.On.prismstart.Close = close
    dialog.On.start.Clicked = start
    dialog.On.cancel.Clicked = close
    logger.debug("Showing Fusion startup prompt")
    dialog.Show()
    try:
        dispatcher.RunLoop()
    finally:
        dialog.Hide()

    if accepted:
        logger.debug("Prism startup accepted")
        Bridge.dispatchAction(fusion, "start")
    else:
        logger.debug("Prism startup declined")


def showStartupPrompt():
    """Show the startup prompt once per Fusion process."""

    Bridge.logSessionStart(fusion)
    pid = Bridge.getFusionPid()
    session = Bridge.getFusionSessionId(pid)
    key = "Prism.StartupPromptSession"
    with Bridge.hostLock(pid):
        if fusion.GetData(key) == session:
            logger.debug("Startup prompt already shown for this Fusion session", fusion_pid=pid)
            return
        fusion.SetData(key, session)
    try:
        makeStartupDialog()
    except Exception:
        logger.exception("Fusion startup prompt failed")
        with Bridge.hostLock(pid):
            if fusion.GetData(key) == session:
                fusion.SetData(key, None)
        raise



if __name__ == "__main__":
    showStartupPrompt()