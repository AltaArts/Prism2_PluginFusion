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
#       Focus the Fusion flow view on the currently active tool
#
#


from typing import Any

import Prism_Fusion_Bridge as Bridge

logger = Bridge.getLogger("FOCUS TOOL")

# 
def calcNewPosition(toolX: int, toolY: int) -> tuple[float, float]:
    '''Convert a tool's flow coordinates into bookmark offsets.

    Args:
        toolX (int): Tool position on the flow's horizontal axis.
        toolY (int): Tool position on the flow's vertical axis.

    Returns:
        tuple[float, float]: Horizontal and vertical offsets for the bookmark.
    '''
    deltax = toolX - (-0.5)
    deltay = toolY - (-0.5)
    # the ratio is the ammount the viewer moves to center the node for each 0.5 units
    xscaled_delta = deltax * (55/0.5)
    yscaled_delta = deltay * (16.5/0.5)

    return xscaled_delta, yscaled_delta

# 
def focusOnTool(comp: Any, tool: Any, scalefactor: float = 0.5):
    '''Center the flow view on a tool using a temporary bookmark.

    Args:
        comp: Fusion composition containing the tool.
        tool: Tool to focus.
        scalefactor (float): Scale to apply to the flow view.
    '''
    flow = comp.CurrentFrame.FlowView

    # tool = comp.Background1
    Xpos, Ypos = flow.GetPosTable(tool).values()
    x, y = calcNewPosition(Xpos, Ypos)

    new_bookmark:dict = {'__flags': 1048832, 
                    'Offset': {'__flags': 256, 1.0: x, 2.0: y}, 
                    'Name': 'prismRefocus', 
                    'Scale': scalefactor}
    
    bookmarks = flow.GetBookmarkList()
    if bookmarks:
        next_key = max(bookmarks.keys()) + 1.0
        bookmarks[next_key] = new_bookmark
    else:
        bookmarks = {}
        bookmarks[1] = new_bookmark

    flow.SetBookmarkList(bookmarks)
    flow.GoToBookmark('prismRefocus')

    # flow.DeleteBookmark('prismRefocus')
    last_item = bookmarks.popitem()
    flow.SetBookmarkList(bookmarks)

########################

def sm_view_FocusStateTool():
    '''Focus the active tool in the current Fusion composition, if present.'''
    comp = fusion.CurrentComp
    focustool = comp.ActiveTool

    if focustool:
        logger.debug("Focusing active Fusion tool")
        focusOnTool(comp, focustool)
    else:
        logger.warning("Cannot focus the flow view: no active Fusion tool")

if __name__ == "__main__":
    sm_view_FocusStateTool()