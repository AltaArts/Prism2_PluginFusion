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
#       Receive Fusion startup and menu actions and forward them to the Prism host.
#
#


from typing import Any

import BlackmagicFusion as bmd
import Prism_Fusion_Bridge as Bridge

logger = Bridge.getLogger("MENU")

MENU_ACTIONS = {"projectBrowser", "saveVersion", "saveComment", "stateManager", "settings"}


###############################
########   DISPATCH   #########

def runAction(fusion: Any, action: str):
    '''Start, reset, or send an action to the Prism process.

    Args:
        fusion: The Fusion session that requested the action.
        action: The startup, reset, or Prism menu action to run.
    '''
    Bridge.logSessionStart(fusion)
    logger.debug("Received Fusion menu action", action=action)
    if action == "session":
        return
    elif action == "reset":
        Bridge.resetHost(fusion)

    elif action == "start" or action in MENU_ACTIONS:
        Bridge.dispatchAction(fusion, action)

    else:
        raise ValueError("Unknown Fusion Prism action: %s" % action)


###############################
########   MESSAGES   #########

def showError(fusion: Any, message: str):
    '''Show a Fusion dialog when a menu action cannot reach Prism.

    Args:
        fusion: The Fusion session that owns the dialog.
        message: The error to display.
    '''
    import tkinter as tk

    root = tk.Tk()
    root.withdraw()
    width, height = 300, 150
    x = (root.winfo_screenwidth() - width) // 2
    y = (root.winfo_screenheight() - height) // 2
    root.destroy()

    ui = fusion.UIManager
    dispatcher = bmd.UIDispatcher(ui)
    dialog = dispatcher.AddWindow(
        {"WindowTitle": "PRISM", "ID": "messagebox", "Geometry": [x, y, width, height], "Spacing": 10},
        [ui.VGroup({"Spacing": 5}, [
            ui.Label({
                "ID": "MessageLabel",
                "Text": message,
                "Alignment": {"AlignHCenter": True, "AlignVCenter": True},
                "WordWrap": True,
            }),
            ui.HGroup({}, [ui.Button({
                "ID": "CloseButton", "Text": "Close", "MinimumSize": [100, 30], "Flat": True,
            })]),
        ])],
    )

    def closeDialog(event: Any):
        '''Exit Fusion's dialog event loop.'''
        dispatcher.ExitLoop()

    dialog.On.CloseButton.Clicked = closeDialog
    dialog.On.messagebox.Close = closeDialog
    dialog.Show()
    dispatcher.RunLoop()
    dialog.Hide()



if __name__ == "__main__":
    try:
        runAction(fusion, prismAction)
    except Exception as exc:
        logger.exception("Unable to run Fusion menu action", action=prismAction)
        message = "Unable to send the Prism command:\n\n%s" % exc
        print("[Prism Error] %s" % message)
        if prismAction in MENU_ACTIONS:
            showError(fusion, message)
        else:
            raise
