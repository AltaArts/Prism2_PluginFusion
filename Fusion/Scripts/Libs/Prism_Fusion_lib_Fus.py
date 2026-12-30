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


##  THIS IS A LIBRARY FOR FUSION COMP FUNCTIONS FOR THE FUSION PRISM PLUGIN  ##
	

import os
import re

import Libs.Prism_Fusion_lib_Helper as Helper

from PrismUtils.Decorators import err_catcher as err_catcher

from typing import TYPE_CHECKING, Union, Dict, Any, Tuple, Any
if TYPE_CHECKING:
    pass
else:
    Tool_ = Any
    Composition_ = Any
    FlowView_ = Any

#   For Python Type Hints
FusionComp = Dict
Tool = Any
ToolOption = Any
Color = int
UUID = str
Toolname = str


from Prism_Fusion_Logger import getLogger
logger = getLogger("LIB FUSION")


#####################################################################################
####   THIS IS A TEMPLATE FOR THE PRISM DATABASE STRUCTURE SAVED TO EACH TOOL    ####

#   Example DataBase Structure:                                 ####   TODO - MAKE SURE IT IS ACCURATE     ####
#
#   Tool:
#       CustomData = {
#				Prism_UUID = "7d1a2de3",
#				Prism_ToolData = {
#					toolName = "SingleLyr-SingleAOV_RGB_master",
#					version = "master",
#					toolUID = "7d1a2de3",
#					mediaId = "SingleLyr-SingleAOV",
#					displayName = "SingleLyr-SingleAOV",
#                   hierarchy = "010_Media/010_Media",
#					mediaType = "3drenders",
#					aov = "RGB",
#					filepath = "N:\\Data\\Projects\\Prism Tests\\01_Production\\Shots\\010_MEDIA\\010_MEDIA\\Renders\\3dRender\\SingleLyr-SingleAOV\\master\\RGB\\010_MEDIA-010_MEDIA_SingleLyr-SingleAOV_master_RGB.0001.exr",
#					extension = ".exr",
#					fuseFormat = "OpenEXRFormat",
#					frame_start = 1,
#					frame_end = 19,
#					listType = "import2d"
#				    Prism_ConnectedNodes = {
#					    wireless_IN = "9ac8d29b",
#					    wireless_OUT = "759785d1"
#				        },
#                   }
#			}


####################################################################################


#####################################
########   COMPOSITION DATA  ########

def getCurrentFileName(comp: Any, origin: Any=None, path: bool=True) -> str:
    '''Read the current composition's file path.

    Args:
        comp: Fusion composition, or None.
        origin: Prism callback origin.
        path (bool): Compatibility argument used by Prism callers.

    Returns:
        str or None: The path, an empty string without a composition, or None on error.
    '''
    try:
        if comp is None:
            currentFileName = ""
        else:
            currentFileName = comp.GetAttrs()["COMPS_FileName"]

        return currentFileName
    
    except Exception as e:
        logger.warning(f"ERROR: Failed to get current filename:\n{e}")


def openScene(fusion: Any, sceneFormats:list[Any], filepath:str, force: bool=False) -> bool:
    '''Ask Fusion to load a supported composition file.

    Args:
        fusion: Fusion scripting object.
        sceneFormats (list): Supported file extensions.
        filepath (str): Composition path.
        force (bool): Compatibility argument used by Prism callers.

    Returns:
        bool: False for an unsupported extension; True after a load attempt.
    '''
    if os.path.splitext(filepath)[1] not in sceneFormats:
        return False

    try:
        fusion.LoadComp(filepath)
        logger.debug(f"Loaded scenefile: {filepath}")
    except:
        logger.warning("ERROR: Failed to load Comp")

    return True


def saveScene(comp: Any, filepath:str, details: Any={}) -> bool:
    '''Save a Fusion composition to the supplied path.

    Args:
        comp: Fusion composition to save.
        filepath (str): Destination file path.
        details (dict): Compatibility metadata supplied by Prism.

    Returns:
        bool: True if Fusion reports a successful save.
    '''
    try:
        #Save function returns True on success, False on failure
        result = comp.Save(filepath)
        if result:
            logger.debug(f"Saved file to {filepath}")
            return True
        else:
            raise Exception
    except:
        logger.warning(f"ERROR: Failed to save {filepath}")
        return False
    

def getFrameRange(comp: Any) -> Tuple[int, int]:
    '''Get the composition's global frame range.

    Args:
        comp: Fusion composition to inspect.

    Returns:
        list: Start and end frames, or two None values on error.
    '''
    try:
        startframe = comp.GetAttrs()["COMPN_GlobalStart"]
        endframe = comp.GetAttrs()["COMPN_GlobalEnd"]
        return [startframe, endframe]
    except:
        logger.warning("ERROR: Failed to get current frame range")
        return [None, None]
    

#	Sets the supplied framerange to the comp
def setFrameRange(comp: Any, startFrame:int, endFrame:int):
    '''Set the global and render frame ranges on a composition.

    Args:
        comp: Fusion composition to update.
        startFrame (int): First frame.
        endFrame (int): Last frame.
    '''
    try:
        comp.SetAttrs(
            {
                "COMPN_GlobalStart": startFrame,
                "COMPN_RenderStart": startFrame,
                "COMPN_GlobalEnd": endFrame,
                "COMPN_RenderEnd": endFrame
            }
        )
        comp.SetPrefs(
            {
                "Comp.Unsorted.GlobalStart": startFrame,
                "Comp.Unsorted.GlobalEnd": endFrame,
            }
        )
    except Exception as e:
        logger.warning(f"ERROR: Could not set framerange in the comp:\n{e}")


def getRenderRange(comp: Any) -> Tuple[int, int]:
    '''Get the composition's render frame range.

    Args:
        comp: Fusion composition to inspect.

    Returns:
        list: Start and end render frames, or two None values on error.
    '''
    try:
        startframe = comp.GetAttrs()["COMPN_RenderStart"]
        endframe = comp.GetAttrs()["COMPN_RenderEnd"]
        return [startframe, endframe]
    except:
        logger.warning("ERROR: Failed to get current render range")
        return [None, None]
    

#	Sets the supplied framerange to the comp
def setRenderRange(comp: Any, startFrame:int, endFrame:int):
    '''Set the composition's render frame range.

    Args:
        comp: Fusion composition to update.
        startFrame (int): First render frame.
        endFrame (int): Last render frame.
    '''
    try:
        comp.SetAttrs(
            {
                "COMPN_RenderStart": startFrame,
                "COMPN_RenderEnd": endFrame
            }
        )

    except Exception as e:
        logger.warning(f"ERROR: Could not set framerange in the comp:\n{e}")


def getFPS(comp: Any) -> float:
    '''Get the composition's frame rate.

    Args:
        comp: Fusion composition to inspect.

    Returns:
        float or None: The frame rate, or None on error.
    '''
    try:
        return comp.GetPrefs()["Comp"]["FrameFormat"]["Rate"]
    except Exception as e:
        logger.warning(f"ERROR: Failed to get the fps from comp:\n{e}")
        return None
    

def setFPS(comp: Any, fps:float) -> Any:
    '''Set the composition's frame rate.

    Args:
        comp: Fusion composition to update.
        fps (float): Frames per second.

    Returns:
        The result returned by Fusion's SetPrefs, or None on error.
    '''
    try:
        return comp.SetPrefs({"Comp.FrameFormat.Rate": fps})
    except:
        logger.warning(f"ERROR: Failed to set the fps to the comp")


def getResolution(comp: Any) -> Tuple[int, int]:
    '''Get the composition's frame dimensions.

    Args:
        comp: Fusion composition to inspect.

    Returns:
        list: Width and height, or two None values on error.
    '''
    try:
        width = comp.GetPrefs()[
            "Comp"]["FrameFormat"]["Width"]
        height = comp.GetPrefs()[
            "Comp"]["FrameFormat"]["Height"]
        
        return [width, height]
    
    except Exception as e:
        logger.warning(f"ERROR: Failed to get the current resolution from the comp:\n{e}")
        return [None, None]


def setResolution(comp: Any, width:int=None, height:int=None):
    '''Set the composition's frame dimensions.

    Args:
        comp: Fusion composition to update.
        width (int): Frame width.
        height (int): Frame height.
    '''
    try:
        comp.SetPrefs(
            {
                "Comp.FrameFormat.Width": width,
                "Comp.FrameFormat.Height": height,
            }
        )
    except Exception as e:
        logger.warning(f"ERROR: Failed to set the resolution to the comp:\n{e}")


def getCurrentFrame(comp: Any) -> int:
    '''Get the composition's current frame.

    Args:
        comp: Fusion composition to inspect.

    Returns:
        int or None: The current frame, or None on error.
    '''
    try:
        return comp.CurrentTime
    
    except:
        logger.warning(f"ERROR: Failed to get current frame from Comp")
        return None


##################################
########   TOOL DATA      ########

def addTool(comp:Composition_, toolType:str, toolData:dict[str, Any]={}, xPos:int=-32768, yPos:int=-32768, autoConnect: int=1) -> Tool:
    '''Create a Fusion tool and apply its Prism data.

    Args:
        comp: Fusion composition receiving the tool.
        toolType (str): Fusion tool type to create.
        toolData (dict): Properties and Prism metadata to apply.
        xPos (int): FlowView X position, or Fusion's default sentinel.
        yPos (int): FlowView Y position, or Fusion's default sentinel.
        autoConnect: Fusion's automatic connection setting.

    Returns:
        The new Fusion tool, or None if creation fails.
    '''
    try:
        tool = comp.AddTool(toolType, xPos, yPos, autoConnect)
        configureTool(tool, toolData)

        return tool
    
    except:
        logger.warning(f"ERROR: Failed to add {toolType} to Comp")
        return None


def configureTool(tool:Tool_, toolData:dict[str, Any]={}):
    '''Apply supported tool settings and save the supplied Prism metadata.

    Args:
        tool: Fusion tool to configure.
        toolData (dict): Tool names, file paths, format, frame range, and metadata.

    Returns:
        The configured Fusion tool.
    '''
    if "toolName" in toolData:
        tool.SetAttrs({'TOOLS_Name' : toolData['toolName']})
    if "nodeName" in toolData:
        tool.SetAttrs({'TOOLS_Name' : toolData['nodeName']})

    if "toolUID" in toolData:
        tool.SetData('Prism_UUID', toolData['toolUID'])
    if "nodeUID" in toolData:
        tool.SetData('Prism_UUID', toolData['nodeUID'])

    if "filepath" in toolData:
        tool.Clip = toolData['filepath']

    if "usdFilepath" in toolData:
        tool["Filename"] = toolData['usdFilepath']

    if "uTexFilepath" in toolData:
        tool["Filename"] = toolData['uTexFilepath']

    if "matXfilePath" in toolData:
        tool["MaterialFile"] = toolData["matXfilePath"]

    if "object3dFilepath" in toolData:
        if toolData["format"] == ".fbx":
            tool["ImportFile"] = toolData['object3dFilepath']
        elif toolData["format"] == ".abc":
            tool["Filename"] = toolData['object3dFilepath']

    if "fuseFormat" in toolData:
        tool["OutputFormat"] = toolData['fuseFormat']

    if "frame_start" in toolData:
        tool.GlobalOut[0] = toolData["frame_end"]
        tool.GlobalIn[0] = toolData["frame_start"]

        tool.ClipTimeStart = 0
        tool.ClipTimeEnd = toolData["frame_end"] - toolData["frame_start"]

        tool.HoldFirstFrame = 0
        tool.HoldLastFrame = 0

    #   TODO    TRYING TO HAVE TOOL SHOW NAME NOT CLIP PATH
    tool.SetAttrs({'TOOLS_NameSet': True})

    addToolData(tool, toolData)

    return tool


def addToolData(tool:Tool_, toolData:dict[str, Any]={}):
    '''Store Prism metadata on a Fusion tool.

    Args:
        tool: Fusion tool receiving the data.
        toolData (dict): Data stored under ``Prism_ToolData``.
    '''
    #   add the DB data to be able to reconstruct it
    tool.SetData('Prism_ToolData', toolData)


def updateToolData(tool:Tool_, updateData:dict[str, Any]={}):
    '''Merge updated values into a tool's stored Prism metadata.

    Args:
        tool: Fusion tool to update.
        updateData (dict): Keys and values to merge.
    '''
    tData = getToolData(tool)

    if tData is None:
        tData = {}

    tData.update(updateData)
    addToolData(tool, tData)


#   Returns Prism Data contained in Tool
def getToolData(tool:Tool) -> dict[str, Any]:
    '''Read Prism metadata stored on a Fusion tool.

    Args:
        tool: Fusion tool to inspect.

    Returns:
        dict or None: Stored data, None for no tool, or an empty dict on error.
    '''
    try:
        if tool:
            toolData = tool.GetData('Prism_ToolData')
            return toolData

    except Exception as e:
        logger.warning(f"ERROR: Unable to get tool data from: {tool}\n{e}")
        return {}
    

def getToolDataByUID(comp: Any, toolUID:str, cache:dict[str, Any]=None) -> dict[str, Any]:
    '''Read stored Prism data from a tool identified by UID.

    Args:
        comp: Fusion composition containing the tool.
        toolUID (str): Prism tool UID.
        cache: Optional collection of tools to search.

    Returns:
        dict or None: The tool's stored Prism data.
    '''
    tool = getToolByUID(comp, toolUID, cache=cache)
    return getToolData(tool)


def getUidFromTool(tool:Tool) -> str:
    '''Read the tool UID from stored Prism metadata.

    Args:
        tool: Fusion tool to inspect.

    Returns:
        str or None: The stored UID, or None if no Prism data exists.
    '''
    tData = getToolData(tool)
    if tData:
        return tData["toolUID"]
    else:
        return None


#   Return list of Tool UIDs for a given State UID
def getUIDsFromStateUIDs(comp: Any, stateUID:str, includeConn:bool=True) -> list[Any]:
    '''Get tool UIDs associated with a Prism state.

    Args:
        comp: Fusion composition to search.
        stateUID (str): UID of the Prism state.
        includeConn (bool): Compatibility argument; currently not used.

    Returns:
        list: UIDs read from the matching tools.
    '''
    uids = []

    tools = getToolsFromStateUIDs(comp, stateUID)

    for tool in tools:
        uids.append(getUidFromTool(tool))

    return uids


def getMediaIDsForType(comp: Any, listType:str) -> list[str]:                    #   TODO
    '''Collect distinct media identifiers for a Prism tool category.

    Args:
        comp: Fusion composition to search.
        listType (str): Stored Prism list type to match.

    Returns:
        list or None: Sorted media identifiers, or None on error.
    '''
    mediaIDs = set()

    try:
        tools = getAllPrismTools(comp)

        for tool in tools:
            tData = getToolData(tool)
            if tData["listType"] == listType:
                mediaIDs.add(tData["mediaId"])
        
        logger.debug("Constructed list of MediaID's")
        return sorted(mediaIDs)
    
    except Exception as e:
        logger.warning(f"ERROR: Unable to get list of MediaID's from database:\n{e}")


#   Creates a group with given tools and returns the Group UID and new UIDs.
@err_catcher(name=__name__)
def groupTools(comp: Any,
               origin: Any,
               groupName:str,
               toolList:list[Any],
               outputTool:Tool = None,
               inputTool:Tool = None,
               pos: Any=None
               ) -> tuple[UUID, list[UUID]]:
    '''Copy tools into a Fusion group and attempt to restore their connections.

    Args:
        comp: Fusion composition containing the tools.
        origin: Prism callback origin.
        groupName (str): Name of the new group.
        toolList (list): Tools to copy into the group.
        outputTool: Optional tool exposed as the group's output.
        inputTool: Optional tool exposed as the group's input.
        pos: Optional FlowView position for the group.

    Returns:
        tuple, bool, or None: Group UID and tool UIDs on success, otherwise a failure value.
    '''
    
    success = False
    toolUIDs = []
    toolsToCopy = dict()
    iOconnections = []

    try:
        for tool in toolList:
            #   Add UUID to list
            uid = getUidFromTool(tool)
            toolUIDs.append(uid)

            #   Copys the settings code
            toolSettings = comp.CopySettings(tool)

            #   Gets the output socket object
            outputSocket = getToolOutputSocket(tool)

            inputNames = []
            #   Gets list of connected tools' input socket objects
            inputs = getInputsFromOutput(tool)
            
            for input in inputs:
                #   Get the tool of the socket and get its name
                parentTool = input.GetTool()
                parentToolName = parentTool.Name
                #   Gets the name of the input socket
                inputName = input.Name
                #   Makes a dict with the input names
                inputDict = {"inputToolName": parentToolName,
                             "inputName": inputName}

                #   Adds the input dict to the list
                inputNames.append(inputDict)

            #   Makes tool I/O dict
            toolIo = {"toolName": tool.Name,
                      "output": outputSocket.Name,
                      "inputs": inputNames}
            
            #   Adds it to the list
            iOconnections.append(toolIo)

            # Add the tool's settings to the all_tools dictionary
            toolsToCopy.update(toolSettings["Tools"])

        success = True
    
    except Exception as e:
        logger.warning(f"ERROR: Unable to copy tool settings:\n{e}")
        return False

    if success:
        #   Deletes the original tools
        for tool in toolList:
            tool.Delete()

    try:
        #   Create group settings code
        gt = {"Tools": {groupName: {"__ctor": "GroupOperator" }}}

        gt["Tools"][groupName]["ViewInfo"] = dict(__ctor="GroupInfo")
        gt["Tools"][groupName]["Inputs"] = dict()
        gt["Tools"][groupName]["Outputs"] = dict()

        #   Add the list of tools settings to the group
        gt["Tools"][groupName]["Tools"] = toolsToCopy

        #   Add an external input using the inputTool
        if inputTool:
            gt["Tools"][groupName]["Inputs"]["Input1"] = dict(
                __ctor="InstanceInput", SourceOp=inputTool.Name, Source="Input"
            )

        #   Add an external output using the outputTool
        if outputTool:
            gt["Tools"][groupName]["Outputs"]["Output1"] = dict(
                __ctor="InstanceOutput", SourceOp=outputTool.Name, Source="Output"
            )

        #   Paste the group settings code into the composition
        comp.Paste(gt)

        #   Reconnect the tools
        for toolDict in iOconnections:
            #   Get the pasted tool from the saved Tool Name
            tool = comp.FindTool(toolDict["toolName"])
            #   Get the new output socket object
            output = getToolOutputSocket(tool)

            #   Iterate through the input list since there can be multiple tools connected
            for inputDict in toolDict["inputs"]:
                #   Get the pasted tool from the saved Tool Name
                inputTool = getToolByName(comp, inputDict["inputToolName"])

                #   Get the input socket object by matching saved name
                input = getMatchingInputSocket(inputTool, inputDict["inputName"])

                #   Connect the two tools via their sockets
                result = connectInputToOutput(input, output)

        if result:
            #   Add UUID to Group Tool
            groupUID = Helper.createUUID()

            #   Find Group Tool
            for tool in getAllTools(comp):
                if tool.Name == groupName:
                    groupTool = tool

            #   Add Prism UUID to Group Tool
            groupTool.SetData('Prism_UUID', groupUID)

            #   Sets Group Tool Position if passed
            if pos:
                flow = comp.CurrentFrame.FlowView
                setToolPosition(flow, groupTool, pos[0], pos[1])

            return groupUID, toolUIDs
        
    except Exception as e:
        logger.warning(f"ERROR: Failed to create group:\n{e}")
        return None
    

##################################
########   TOOL LOOKUP    ########

def getAllTools(comp: Any, selected:bool=False, cache:dict[str, Any]=None) -> list[Any]:
    '''Get composition tools or return the supplied cached tools.

    Args:
        comp: Fusion composition to search.
        selected (bool): Request only selected tools when not using a cache.
        cache: Optional dictionary or iterable of tools.

    Returns:
        list: Fusion tools from the composition or cache.
    '''
    # Check if cache is provided and ensure it's a dictionary
    if cache is not None:
        if isinstance(cache, dict):
            return list(cache.values())
        else:
            # If it's already a list, just return it
            return list(cache)
    return list(comp.GetToolList(selected).values())

    
def getAllPrismTools(comp: Any, selected:bool=False, category:str=None, toolType:str=None, cache:dict[str, Any]=None) -> list[Any]:
    '''Find tools with Prism UIDs, optionally filtering their category and type.

    Args:
        comp: Fusion composition to search.
        selected (bool): Search selected tools only.
        category (str or None): Stored Prism list type to match.
        toolType (str or None): Fusion tool type to match.
        cache: Optional collection of tools to search.

    Returns:
        list: Matching Fusion tools.
    '''
    #   Every call into Fusion is slow, so only request what is needed
    if toolType is not None and cache is None:
        allTools = list(comp.GetToolList(selected, toolType).values())
    else:
        allTools = getAllTools(comp, selected=selected, cache=cache)
        if toolType is not None:
            allTools = [tool for tool in allTools if getToolType(tool) == toolType]

    prismTools = []

    for tool in allTools:
        #   Only check the UUID, as groups do not have tool data
        if not tool.GetData("Prism_UUID"):
            continue
        if category is not None and (getToolData(tool) or {}).get("listType") != category:
            continue
        prismTools.append(tool)

    return prismTools


def getPrismToolMap(comp: Any) -> dict[str, Any]:
    '''Map Prism UIDs to tools with a single pass over the composition.

    Use this instead of repeated getToolByUID() calls when handling many tools.

    Args:
        comp: Fusion composition to search.

    Returns:
        dict: Tools keyed by Prism UID.
    '''
    toolMap = {}
    for tool in getAllTools(comp):
        uid = tool.GetData("Prism_UUID")
        if uid:
            toolMap.setdefault(uid, tool)

    return toolMap


def getToolByUID(comp: Any, toolUID:str, cache:dict[str, Any]=None) -> Tool:
    '''Find a Prism tool by its UID.

    Args:
        comp: Fusion composition to search.
        toolUID (str): Prism UID to find.
        cache: Optional collection of tools to search.

    Returns:
        The matching Fusion tool, or None if it cannot be found.
    '''
    try:
        if toolUID:
            for tool in getAllTools(comp, cache=cache):
                if toolUID == tool.GetData('Prism_UUID'):
                    return tool
            
        return None
    
    except Exception as e:
        logger.warning(f"ERROR: Unable to get tool by UID: {toolUID}\n{e}")
        return None
        

def toolExists(comp: Any, toolUID:str, cache:dict[str, Any]=None) -> bool:
    '''Check whether the tool with a Prism UID exists in the tool collection.

    Args:
        comp: Fusion composition to search.
        toolUID (str): Prism UID to find.
        cache: Optional collection of tools to search.

    Returns:
        bool: True if the tool's Fusion unique ID is present.
    '''
    searchTool = getToolByUID(comp, toolUID, cache=cache)
    if not searchTool:
        return False

    searchTool_FusID = searchTool.GetAttrs("TOOLS_UniqueID")

    allTools = getAllTools(comp, cache=cache)
    return any(searchTool_FusID == tool.GetAttrs("TOOLS_UniqueID") for tool in allTools)


#   Return Tool's Name
def getToolName(tool:Tool) -> str:
    '''Get a Fusion tool's name.

    Args:
        tool: Fusion tool to inspect.

    Returns:
        str: The tool name.
    '''
    return tool.Name


#   Return Tool's Name
def getToolNameByUID(comp: Any, toolUID:str) -> str:
    '''Get the name of a Prism tool identified by UID.

    Args:
        comp: Fusion composition to search.
        toolUID (str): Prism UID to find.

    Returns:
        str: The matching tool's name.
    '''
    tool = getToolByUID(comp, toolUID)
    return getToolName(tool)


#   Returns tool that matches name
def getToolByName(comp: Any, toolName:str) -> Tool:
    '''Find a Prism-tagged tool by its Fusion name.

    Args:
        comp: Fusion composition to search.
        toolName (str): Tool name to match.

    Returns:
        The matching tool, or None if it cannot be found.
    '''
    try:
        for tool in getAllPrismTools(comp):
            if tool.Name == toolName:
                return tool
        logger.warning(f"ERROR: No tool found with the name: {toolName}")
        return None
    
    except Exception as e:
        logger.warning(f"ERROR: Uanble to match {toolName}:\n{e}")
        return None


#   Returns type of tool
def getToolType(tool:Tool) -> str:
    '''Get a Fusion tool's registered type.

    Args:
        tool: Fusion tool to inspect.

    Returns:
        str or None: The registered type, or None on error.
    '''
    try:
        return tool.GetAttrs("TOOLS_RegID")
    except:
        logger.warning("ERROR: Cannot Retrieve Tool type")
        return None


#   Returns all tools of specified type
def getAllToolsByType(comp: Any, toolType:str) -> list[Tool]:
    '''Find Prism-tagged tools of a particular Fusion type.

    Args:
        comp: Fusion composition to search.
        toolType (str): Registered Fusion tool type.

    Returns:
        list or None: Matching tools, or None on error.
    '''
    try:
        toolList = []
        for tool in getAllPrismTools(comp):
            if getToolType(tool) == toolType:
                toolList.append(tool)

        return toolList
    except:
        logger.warning(f"ERROR: Unable to get all {toolType} tools from the Comp")
        return None


#   Return list of Tool UIDs for a given State UID
def getToolsFromStateUIDs(comp: Any, stateUID:str) -> list[Any]:
    '''Find Prism tools associated with a state UID.

    Args:
        comp: Fusion composition to search.
        stateUID (str): UID of the Prism state.

    Returns:
        list: Matching tools, or an empty list on error.
    '''
    toolList = []

    try:
        for tool in getAllPrismTools(comp):
            tData = getToolData(tool)
            if tData and "stateUID" in tData and tData["stateUID"] == stateUID:
                toolList.append(tool)

        return toolList
    
    except:
        logger.warning(f"ERROR:  Unable to get Tools from Comp for State UID {stateUID}")
        return []


#   Returns tools selected in Comp with optional Tool Type
def getSelectedTools(comp: Any, toolType:str=None) -> list[Tool]:
    '''Get selected composition tools, optionally filtered by type.

    Args:
        comp: Fusion composition to search.
        toolType (str or None): Registered Fusion type to match.

    Returns:
        list or None: Selected tools, or None on error.
    '''
    try:
        toolList = []
        for tool in getAllTools(comp, selected=True):
            if toolType:
                if getToolType(tool) == toolType:
                    toolList.append(tool)
            else:
                toolList.append(tool)

        return toolList
    
    except:
        logger.warning(f"ERROR: Unable to get all {toolType} tools from the Comp")
        return None


#   Gets the database record for a given importData dict
def getUIDsFromImportData(comp: Any, importData:dict[str, Any], category:str=None, toolType:str=None) -> dict[str, Any]:
    '''Find Prism tool UIDs matching available media context fields.

    Args:
        comp: Fusion composition to search.
        importData (dict): Media context, updated with ``mediaId`` if absent.
        category (str or None): Prism list type to match.
        toolType (str or None): Fusion tool type to match.

    Returns:
        list: Matching tool UIDs, or an empty list if no match is found.
    '''
    #   Make copy and re-assign MediaID
    importData_copy = importData
    if "mediaId" not in importData_copy:
        importData_copy["mediaId"] = importData_copy.get("identifier", None)
    
    uids = []
    
    try:
        #   Get the requested node listType
        prismTools = getAllPrismTools(comp, category=category, toolType=toolType)

        if not prismTools:
            logger.debug(f"No Tools in the Comp")
            return []

        #   List of items to compare
        compareKeys = ["mediaId", "mediaType", "extension", "aov", "channel", "itemType", "asset", "sequence", "shot"]

        # Search for a record matching all the available items
        for tool in prismTools:
            match = True  # Assume match unless proven otherwise
            tData = getToolData(tool)
            
            #   Iterate through keys and compare if exist in both dicts
            for key in compareKeys:
                if key in importData_copy and key in tData:
                    import_value = importData_copy.get(key, None)
                    node_value = tData.get(key, None)
                    
                    #   Check for match
                    if import_value != node_value:
                        match = False
                        break  # No need to check further

            # Add to UID list if exists
            if match:
                uids.append(tData["toolUID"])

        return uids
    
    except:
        logger.warning(f"No nodes found with mediaId '{importData['identifier']}'.")
        return []


#   Tries to find last tool in the flow
def getLastTool(comp: Any) -> Tool | None:
    '''Find the first composition tool without a connected output.

    Args:
        comp: Fusion composition to search.

    Returns:
        A Fusion tool, or None if no suitable tool is found.
    '''
    try:
        for tool in comp.GetToolList(False).values():
            if not hasConnectedOutputs(tool):
                return tool
        return None
    except:
        return None
        

#   Returns the Connected Nodes for a given Node
def getConnectedNodes(comp: Any, tool: Any) -> Union[list | None]:
    '''Read connected tool UIDs from a tool's stored Prism data.

    Args:
        comp: Fusion composition supplied by the caller.
        tool: Tool whose Prism data is inspected.

    Returns:
        list or None: Stored connection UIDs, or None on error.
    '''
    try:
        toolData = getToolData(tool)
        if "connectedNodes" not in toolData:
                return []
            
        else:
            connectedNodes = toolData["connectedNodes"]

        #   If connected nodes is a dict with names
        if isinstance(connectedNodes, dict):
            connUIDs = []
            for name, uid in connectedNodes.items():
                connUIDs.append(uid)

            return connUIDs
        #   If connected nodes is just a list of UIDs
        else:
            return connectedNodes

    except:
        logger.warning(f"ERROR: Unable to get connected nodes for {UUID}")
        return None


######################################
########   TOOL CONNECTIONS   ########

def isPassThrough(comp: Any, toolUID:str=None, tool:str=None) -> bool:
    '''Read a tool's pass-through state.

    Args:
        comp: Fusion composition used to resolve the UID.
        toolUID (str or None): Optional Prism UID of the tool.
        tool: Fusion tool to use when no UID is supplied.

    Returns:
        bool or None: The pass-through state, or a falsy value without a tool.
    '''
    if toolUID:
        tool = getToolByUID(comp, toolUID)
    return tool and tool.GetAttrs({"TOOLS_Name"})["TOOLB_PassThrough"]


#	Sets the Fusion node's passthrough
def setPassThrough(comp: Any, toolUID:str=None, tool:str=None, passThrough: bool=False):
    '''Set a Fusion tool's pass-through state.

    Args:
        comp: Fusion composition used to resolve the UID.
        toolUID (str or None): Optional Prism UID of the tool.
        tool: Fusion tool to use when no UID is supplied.
        passThrough (bool): Desired pass-through state.
    '''
    if toolUID:
        tool = getToolByUID(comp, toolUID)
    tool.SetAttrs({"TOOLB_PassThrough": passThrough})


#   Finds if tool has any outputs connected
def hasConnectedOutputs(tool: Any) -> bool:
    '''Check whether a tool has an output connected to another input.

    Args:
        tool: Fusion tool to inspect.

    Returns:
        bool: True if a connected output is found.
    '''
    if not tool:
        return False

    outputList = tool.GetOutputList()
    for output in outputList.values():
        if output is not None and hasattr(output, 'GetConnectedInput'):
            # Check if the output has any connected inputs in other tools
            try:
                connection = output.GetConnectedInputs()
                if connection != {}:
                    return True
            except:
                return False

    return False    


#   Finds if tool has an input connected
def hasConnectedInput(tool: Any) -> bool:
    '''Check whether a tool's main input has a connected output.

    Args:
        tool: Fusion tool to inspect.

    Returns:
        bool: True if the input is connected.
    '''
    if not tool:
        return False

    try:
        if tool.Input.GetConnectedOutput():
            logger.debug(f"{tool} has a connected input")
            return True
        else:
            logger.debug(f"{tool} has no connected input")
            return False
    except:
        logger.warning(f"ERROR: Unable to check inputs for {tool}")
        return False    


#   Connects two tools
def connectTools(toolFrom:Tool, toolTo:Tool) -> bool:
    '''Connect a source tool to the destination's first main input.

    Args:
        toolFrom: Source Fusion tool.
        toolTo: Destination Fusion tool.

    Returns:
        bool: True if the connection call succeeds.
    '''
    try:
        #   Connect MainOutput to 1st MainInput (works for most situations)
        toolTo.FindMainInput(1).ConnectTo(toolFrom)
        return True
    
    except Exception as e:
        logger.warning(f"ERROR: Could not connect {toolFrom} into {toolTo}:\n{e}")
        return False


#   Takes Fusion input and output objects and makes connection
def connectInputToOutput(input:ToolOption, output:ToolOption) -> bool:
    '''Connect a Fusion input socket to an output socket.

    Args:
        input: Destination input socket.
        output: Source output socket.

    Returns:
        bool: True if the connection call succeeds.
    '''
    try:
        #   Connects input socket object to output socket object
        input.ConnectTo(output)
        return True
    
    except Exception as e:
        logger.warning(f"ERROR: Unable to make connections:\n{e}")
        return False


#   Returns output socket object
def getToolOutputSocket(tool: Any) -> ToolOption:
    '''Find a Fusion tool's first main output socket.

    Args:
        tool: Fusion tool to inspect.

    Returns:
        The output socket, or None on error.
    '''
    try:
        return tool.FindMainOutput(1)
    except:
        logger.warning(f"ERROR: Could not get tool output for {tool}")
        return None
    

#   Returns list of input sockets that are connected to the tool's output
def getInputsFromOutput(tool: Any) -> list[ToolOption]:
    '''Find input sockets connected to a tool's first main output.

    Args:
        tool: Fusion tool to inspect.

    Returns:
        list or None: Connected input sockets, or None on error.
    '''
    try:
        #   Gets the Fusion table of inputs
        inputsDict = tool.FindMainOutput(1).GetConnectedInputs()
        inputsList = []
        #   Itterates over ther table and extracts the objects
        for inputIdx, inputTool in inputsDict.items():
            if inputTool:
                inputsList.append(inputTool)
        
        return inputsList

    except:
        logger.warning(f"ERROR: Could not get tool's connected inputs to output for {tool}")
        return None


#   Returns matching input socket from Input name
def getMatchingInputSocket(tool: Any, inputName:str) -> ToolOption:
    '''Find an input socket by its displayed name.

    Args:
        tool: Fusion tool whose inputs are searched.
        inputName (str): Input name to match.

    Returns:
        The matching input socket, or None if it cannot be found.
    '''
    try:
        #   Gets the Fusion table of inputs
        inputs = tool.GetInputList()

        #   Itterates over ther table and extracts the objects
        for inputIdx, inputTool in inputs.items():
            if inputTool:
                #   Return input object if it matches the name
                if inputTool.Name == inputName:
                    return inputTool
                
        #   If no match
        logger.warning(f"ERROR: Unable to find matching input socket: {inputName}")
        return None
    except Exception as e:
        logger.warning(f"ERROR: Failed to match input socket {inputName}:\n{e}")
        return None


#   Finds if tool has an input connected
def getToolBefore(tool: Any) -> Tool:
    '''Get the output connected to a tool's first main input.

    Args:
        tool: Fusion tool to inspect.

    Returns:
        The connected output socket, or None on error.
    '''
    try:
        return tool.FindMainInput(1).GetConnectedOutput()
    except:
        logger.warning(f"ERROR: Could not get the tool connected to {tool}")
        return None


#	Sets up the name based on avail data
##################################
########   TOOL NAMES     ########

def makeLdrName(importItem:dict[str, Any], importData:dict[str, Any]) -> str:
    '''Build a Loader name from entity, media, channel, and version data.

    Args:
        importItem (dict): Media identifier, AOV, channel, and version data.
        importData (dict): Entity type and asset or shot context.

    Returns:
        str or None: The Loader name, or None on error.
    '''
    try:
        #   Use Asset name or Seq/Shot Name as prefix
        if importData["itemType"] == "asset":
            ldrName = importData["asset"]
        elif importData["itemType"] == "shot":
            ldrName = f"{importData['sequence']}_{importData['shot']}"
        else:
            ldrName = ""

        #   Deal with Fusion not allowing the first charactor bring a digit - add an underscore
        if ldrName[0].isdigit():
            ldrName = f"_{ldrName}"

        #   Append MediaID
        ldrName = ldrName + "_" + (importItem.get('identifier') or importItem.get("mediaId"))

        #   Append AOV/Channel if they exist
        if "aov" in importItem:
            ldrName = ldrName + f"_{importItem['aov']}"
        if "channel" in importItem:
            ldrName = ldrName + f"_{importItem['channel']}"

        #   Append version number
        ldrName = ldrName + f"_{importItem['version']}"
        
        return ldrName
    
    except Exception as e:
        logger.warning(f"ERROR: Unable to make Loader name from Import Data:\n{e}")
        return None
    

#	Sets up the name based on avail data
def makeWirelessName(importData:dict[str, Any]) -> str:
    '''Build a Wireless tool name from media, AOV, and channel data.

    Args:
        importData (dict): Prism media or stored tool data.

    Returns:
        str or None: The Wireless base name, or None on error.
    '''
    try:
        wirelessName = (importData.get('identifier')
                        or importData.get("mediaId")
                        or importData.get("Prism_MediaID"))

        if "aov" in importData:
            wirelessName = wirelessName + f"_{importData['aov']}"
        elif "Prism_AOV" in importData:
            wirelessName = wirelessName + f"_{importData['Prism_AOV']}"

        if "channel" in importData:
            wirelessName = wirelessName + f"_{importData['channel']}"
        elif "Prism_Channel" in importData:
            wirelessName = wirelessName + f"_{importData['Prism_Channel']}"

        return wirelessName
    
    except Exception as e:
        logger.warning(f"ERROR: Unable to make Wireless base name from Import Data:\n{e}")
        return None
    

##  THIS COMMENTS OUT A DUPLICATE METHOD    ##
##  vvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvv    ##

#   The name of this function comes for its initial use to position
#   the "state manager node" that what used before using SetData.

# def setToolPosition(comp, node, find_min=True, x_offset=-2, y_offset=0, ignore_node_type:str=None, refNode:Tool=None):
#     # Get the active composition
#     flow = comp.CurrentFrame.FlowView

#     if not comp:
#         # No active composition
#         return

#     # Get all nodes in the composition
#     all_nodes = comp.GetToolList(False).values()

#     if not all_nodes:
#         flow.SetPos(node, 0, 0)
#         return

#     # xmost_node, thresh_x_position, thresh_y_position = self.find_extreme_position(node, ignore_node_type, find_min)

#     # if xmost_node:
#     if refNode:
#         thresh_x_position, thresh_y_position = postable = flow.GetPosTable(refNode).values()
#         setToolPosition(flow, node, thresh_x_position + x_offset, thresh_y_position + y_offset)
#     else:
#         flow.Select()
#         x,y = findLastClickPosition(comp)
#         flow.SetPos(node, x, y)

##  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^   ##
##  REMOVE IF NO ERRORS                         ##



#   Returns Position of Tool
# 
##################################
########   FLOWVIEW       ########

def getToolPosition(comp: Any, tool:Tool) -> Tuple[float, float]:
    '''Get a tool's position in the composition FlowView.

    Args:
        comp: Fusion composition containing the tool.
        tool: Tool to inspect.

    Returns:
        list or tuple: X and Y coordinates, or (0, 0) on error.
    '''
    flow = comp.CurrentFrame.FlowView
    try:
        return list(flow.GetPosTable(tool).values())
    except:
        logger.debug(f"ERROR: Unable to get position of {tool}.")
        return 0, 0


#   Set Tool Position in Comp
# 
def setToolPosition(flow: Any, tool:Tool, xPos:float, yPos:float):
    '''Set a Fusion tool's FlowView position.

    Args:
        flow: Fusion FlowView.
        tool: Tool to move.
        xPos (float): X coordinate.
        yPos (float): Y coordinate.
    '''
    try:
        flow.SetPos(tool, xPos, yPos)

    except:
        logger.warning(f"ERROR: Unable to set position of {tool}")


#   Sets Tool Position Relative to Another Tool
# 
def setToolPosRelative(comp: Any, tool: Any, refTool: Any, x_offset:float=1, y_offset:float=0):
    '''Position a tool relative to another tool.

    Args:
        comp: Fusion composition containing the tools.
        tool: Tool to move.
        refTool: Reference tool.
        x_offset (float): Horizontal offset from the reference.
        y_offset (float): Vertical offset from the reference.
    '''
    try:
        flow = comp.CurrentFrame.FlowView

        #   Get Position of Ref Tool
        x, y = getToolPosition(comp, refTool)

        #   Set Tool Position with Offset
        setToolPosition(flow, tool, x + x_offset, y + y_offset)
    except:
        logger.warning(f"ERROR: Unable to set {tool} position relative to {refTool}")


#   Set Tool Position Depending on Type

def setToolToLeft(comp: Any, tool: Any, refNode: Any=None, x_offset:float=0, y_offset:float=1):
    '''Place a tool below a Prism Loader, left of another tool, or at the origin.

    Args:
        comp: Fusion composition containing the tools.
        tool: Tool to move.
        refNode: Optional reference tool.
        x_offset (float): Compatibility argument; currently not used.
        y_offset (float): Compatibility argument; currently not used.
    '''
    try:
        if refNode:
            #   Checks if it is a Loader from Prism
            if getToolType(refNode) == "Loader" and getToolData(refNode) != {}:
                #   Set Under other Loaders
                setToolPosRelative(comp, tool, refNode, x_offset = 0, y_offset = 1)
            else:
                #   Set to the Left of Flow
                setToolPosRelative(comp, tool, refNode, x_offset = -8, y_offset = 0)
        else:
            #   Just put in position
            flow = comp.CurrentFrame.FlowView
            setToolPosition(flow, tool, 0, 0)

    except:
        logger.warning(f"ERROR: Unable to set {tool} to the left")


#   Checks if Tool is within a Threshold Distance of Another Tool OR Position

def isToolNearTool(comp: Any, tool: Any, refTool:Tool=None, refPos:Tuple[float, float]=None, thresh:float=3) -> bool:
    '''Check whether a tool is within an X and Y distance of a reference.

    Args:
        comp: Fusion composition containing the tools.
        tool: Tool to inspect.
        refTool: Optional reference tool.
        refPos: Reference position used when no tool is supplied.
        thresh (float): Maximum distance on each axis.

    Returns:
        bool: True when near the reference or when the check cannot be completed.
    '''
    flow = comp.CurrentFrame.FlowView

    try:
        #   If given a ref Tool, get its position
        if refTool:
            refPos = getToolPosition(comp, refTool)

        #   Make sure the position is a dict for Fusion
        if not isinstance(refPos, list):
            logger.warning("ERROR: Unable to check tool proximity, incorrect reference position.")
            return True
        
        #   Get position of Tool
        toolPos = getToolPosition(comp, tool)

        #   Calculate distances
        distX = abs(toolPos[0] - refPos[0])
        distY = abs(toolPos[1] - refPos[1])

        #   If both X and Y are within Threshold
        if distX <= thresh and distY <= thresh:
            return True
        else:
            return False
    except:
        logger.warning("ERROR: Unable to check tool proximity.")
        return True



def matchToolPos(comp: Any, nodeTomove:Tool_, nodeInPos:Tool_):
    '''Move a tool to another tool's FlowView position.

    Args:
        comp: Fusion composition containing the tools.
        nodeTomove: Tool to move.
        nodeInPos: Reference tool.
    '''
    flow = comp.CurrentFrame.FlowView
    x,y = getToolPosition(comp, nodeInPos)
    setToolPosition(flow, nodeTomove, x, y)


#   Get last click on comp view.

def findLastClickPosition(comp:Composition_) -> list[float, float]:
    '''Determine the last FlowView click position using a temporary tool.

    Args:
        comp: Fusion composition to inspect.

    Returns:
        tuple: X and Y coordinates, or (0, 0) on error.
    '''
    try:
        flow:FlowView_ = comp.CurrentFrame.FlowView
        # Store selection
        origSel:list[Tool_] = comp.GetToolList(True).values()
        # Deselect all
        flow.Select()

        posNode:Tool_|None = comp.AddToolAction("Background")
        
        if not posNode:
            posNode = comp.AddTool("Background", xpos=-32768, ypos=-32768)
        
        x,y = getToolPosition(comp, posNode)
        posNode.Delete()

        selectToolList(flow, origSel)

        return x,y
    
    except:
        return 0,0
    # return -32768, -32768



def selectToolList(flow:FlowView_, tools:list[Tool_]):
    '''Select each supplied tool in a Fusion FlowView.

    Args:
        flow: Fusion FlowView.
        tools (list): Tools to select.
    '''
    for t in tools:
        flow.Select(t)


def posRelativeToTool(comp: Any, tool: Any, xoffset:float=3) -> bool:
    '''Position and try to connect a tool relative to the active selection.

    Args:
        comp: Fusion composition containing the tools.
        tool: Tool to position.
        xoffset (float): Horizontal distance from the active tool.

    Returns:
        bool: True when the tool was positioned relative to a selection.
    '''
    flow = comp.CurrentFrame.FlowView
    #check if there is selection
    if len(comp.GetToolList(True).values()) > 0:
        try:
            activeNode = comp.ActiveTool()
        except:
            activeNode = comp.GetToolList(True)[1]
        if not activeNode.Name == tool.Name:
            postable = flow.GetPosTable(activeNode)
            if postable:
                x, y = postable.values()
                flow.SetPos(tool, x + xoffset, y)
                try:
                    tool.ConnectInput('Input', activeNode)
                except:
                    pass
                return True

    return False


# Arranges nodes in a vertical stack

def stackToolsByList(comp: Any, toolList: list[Tool], xoffset:float=0, yoffset:float=1) -> tuple[Any, ...]:
    '''Arrange tools relative to the first tool and calculate their center.

    Args:
        comp: Fusion composition containing the tools.
        toolList (list): Tools to arrange.
        xoffset (float): Horizontal offset for tools after the first.
        yoffset (float): Vertical step between tools.

    Returns:
        tuple or None: Average X and Y coordinates, or None for an empty list.
    '''
    flow = comp.CurrentFrame.FlowView

    # Ensure there is at least one tool to stack
    if not toolList:
        return

    # Initialize variables to calculate the average position
    totalX, totalY = 0, 0

    # Get the position of the first tool
    refNode = toolList[0]
    refPos = flow.GetPosTable(refNode)
    x, y = refPos.values()

    # Iterate through the tools and set their positions
    for i, tool in enumerate(toolList):
        # Get the new Y position based on the offset
        if i == 0:  # The first tool doesn't move
            newX = x
            newY = y
        else:
            # For each other tools, stack vertically
            newX = x + xoffset
            newY = y + i * yoffset

        # Set the new position for each tool
        flow.SetPos(tool, newX, newY)

        # Add the position to the total
        totalX += newX
        totalY += newY

    # Calculate the average position
    avgX = totalX / len(toolList)
    avgY = totalY / len(toolList)

    return avgX, avgY


#	Arranges nodes in a vertcal stack

def stackToolsByType(comp: Any, nodetostack:Tool, yoffset:float=3, tooltype:str="Saver"):
    '''Position a tool below the lowest tool of a specified type.

    Args:
        comp: Fusion composition containing the tools.
        nodetostack: Tool to move.
        yoffset (float): Vertical offset below the reference.
        tooltype (str): Fusion tool type to use as a reference.
    '''
    flow = comp.CurrentFrame.FlowView

    origx, origy = flow.GetPosTable(nodetostack).values()

    toollist = comp.GetToolList().values()
    
    thresh_y_position = -float('inf')
    upmost_node = None		

    # Find the upmost node
    for node in toollist:
        try:
            if node.Name == nodetostack.Name:
                    continue
            
            if node.GetAttrs("TOOLS_RegID") == tooltype:
                postable = flow.GetPosTable(node)
                y = thresh_y_position
                #check if node has a postable.
                if postable:
                    # Get the node's position
                    x,y = postable.values()

                    if y > thresh_y_position:
                        thresh_y_position = y
                        upmost_node = node
        except Exception as e:
            logger.warning(f"ERROR: Unable to stack nodes:\n{e}")

    if upmost_node:
        #set pos to the leftmost or rightmost node
        flow.SetPos(nodetostack, origx, thresh_y_position + yoffset)


def findLeftmostLowerTool(comp: Any, threshold:float=0.5) -> Tool:
    '''Find a leftmost tool, preferring the lowest tool when horizontally close.

    Args:
        comp: Fusion composition to search.
        threshold (float): Maximum horizontal distance for the lower preference.

    Returns:
        A Fusion tool, or None if no suitable tool is found.
    '''
    flow = comp.CurrentFrame.FlowView

    try:
        nodes = [t for t in comp.GetToolList(False).values() if flow.GetPosTable(t) and not t.GetAttrs('TOOLS_RegID')=='Underlay']
        if len(nodes) == 0:
            return None

        leftmost = min(nodes, key=lambda p: flow.GetPosTable(p)[1])
        downmost = max(nodes, key=lambda p: flow.GetPosTable(p)[2])

        if abs(flow.GetPosTable(downmost)[1] - flow.GetPosTable(leftmost)[1]) <= threshold:
            return downmost
        else:
            return leftmost
    except:
        logger.warning("ERROR: Failed to find leftmost lower node")
        return None
    
def findLeftmostUpperTool(comp: Any, threshold: float = 0.5, toolType:str = None) -> Tool:
    '''Find a leftmost tool, preferring the uppermost when horizontally close.

    Args:
        comp: Fusion composition to search.
        threshold (float): Maximum horizontal distance for the upper preference.
        toolType (str or None): Optional Fusion tool type filter.

    Returns:
        A Fusion tool, or None if no suitable tool is found.
    '''
    flow = comp.CurrentFrame.FlowView

    try:
        tool_list = comp.GetToolList(False, toolType) if toolType else comp.GetToolList(False)

        nodes = [
            t for t in tool_list.values()
            if flow.GetPosTable(t) and t.GetAttrs('TOOLS_RegID') != 'Underlay'
        ]

        if not nodes:
            return None

        leftmost = min(nodes, key=lambda t: flow.GetPosTable(t)[1])   # Smallest x (leftmost)
        upmost   = min(nodes, key=lambda t: flow.GetPosTable(t)[2])   # Smallest y (upmost)

        if abs(flow.GetPosTable(upmost)[1] - flow.GetPosTable(leftmost)[1]) <= threshold:
            return upmost
        else:
            return leftmost

    except Exception as e:
        logger.warning(f"ERROR: Failed to find leftmost upper node: {e}")
        return None


def getRefPosition(comp:Composition_, flow:FlowView_) -> tuple[float,float]:
    '''Get the active tool's position or the last FlowView click position.

    Args:
        comp: Fusion composition to inspect.
        flow: The composition's FlowView.

    Returns:
        tuple: Reference X and Y coordinates.
    '''
    #try to get an active tool to set a ref position
    activetool:Tool_ = None
    try:
        activetool = comp.ActiveTool()
    except:
        pass
    if activetool and not activetool.GetAttrs("TOOLS_RegID") =="BezierSpline":
        atx, aty = flow.GetPosTable(activetool).values()
    else:
        atx, aty = findLastClickPosition(comp)

    return atx, aty


##################################
########   EXR CHANNELS   ########

def getEXRLayers(comp: Composition_, filepath: str) -> list[Any]:
    '''Read EXR layer names using a temporary Fusion Loader.

    Args:
        comp: Fusion composition used to create the temporary Loader.
        filepath (str): EXR file path.

    Returns:
        list: Sorted layer names, or an empty list for invalid input or errors.
    '''
    if not filepath or not filepath.lower().endswith(".exr"):
        return []

    tempLoader = None
    layers = set()

    try:
        #   Create Temp Loader 
        with Helper.LOCK_UNDO_BLOCK(comp):
            tempLoader = addTool(comp, "Loader", xPos=0, yPos=0)

        if not tempLoader:
            return []

        #   Assign the EXR file
        tempLoader.Clip[1] = filepath

        #   Get All Layers from Loader
        channels  = getLoaderChannels(tempLoader)

        for chan in channels:
            layer = ".".join(chan.split(".")[:-1]) if "." in chan else chan
            layers.add(layer)

    except Exception as e:
        logger.warning(f"ERROR: Unable to Create Temp Loader: {e}")
        return []

    finally:
        #   Remove Temp Loader
        if tempLoader:
            try:
                tempLoader.Delete()
            except:
                logger.warning("ERROR: Unable to Delete Temporary Loader")

    return sorted(layers)


def getLoaderChannels(tool: Any) -> list[str]:
    '''Get the nonstandard EXR channel names exposed by a Loader.

    Args:
        tool: Fusion Loader with an OpenEXR clip.

    Returns:
        list[str]: Sorted channel names excluding common RGBA names.
    '''
    # Get all loader channels and filter out the ones to skip
    skip = {			
        "SomethingThatWontMatchHopefully".lower(),
        "r", 
        "red", 
        "g", 
        "green", 
        "b", 
        "blue", 
        "a", 
        "alpha",
        "rgb","rgb.r","rgb.g","rgb.b","rgb.a", # Mantra channels
    }
    sourceChannels = tool.Clip1.OpenEXRFormat.RedName.GetAttrs("INPIDT_ComboControl_ID")
    allChannels = []
    for channelName in sourceChannels.values():
        if channelName.lower() not in skip:
            allChannels.append(channelName)

    # Sort the channel list
    sortedChannels = sorted(allChannels)

    return sortedChannels


def normalizeLayerNames(layers:list[str]) -> list[str]:
    '''Convert layer names to the prefixes used by getChannelData.

    Prism strips only some channel suffixes, so names such as "Normal.X",
    "UV.U" or "Crypto.a" can be returned in place of their layer.

    Args:
        layers (list[str]): Layer names, possibly including channel suffixes.

    Returns:
        list[str]: Unique layer names in their original order.
    '''
    names = []
    for layer in layers:
        prefix, _, suffix = layer.rpartition(".")
        if prefix and suffix.lower() in ("a", "alpha", "x", "y", "u", "v", "w"):
            layer = prefix

        if layer not in names:
            names.append(layer)

    return names


def getChannelData(loaderChannels:list[Any]) -> dict[str, Any]:
    '''Group dotted channel names by their prefix.

    Args:
        loaderChannels (list): Channel names returned by a Loader.

    Returns:
        dict or None: Prefixes mapped to channel names, or None on error.
    '''
    try:
        channelData = {}

        for channelName in loaderChannels:
            # Get prefix and channel from full channel name using regex
            match = re.match(r"(.+)\.(.+)", channelName)
            if match:
                prefix, channel = match.groups()

                # Use setdefault to initialize channels if prefix is encountered for the first time
                channels = channelData.setdefault(prefix, [])

                # Add full channel name to assigned channels of current prefix
                channels.append(channelName)

        return channelData
    
    except:
        logger.warning("ERROR: Failed to get channel data")
        return None
    

###### VIEW FOCUS ######

# 
def calcNewPosition(toolX: int, toolY: int) -> tuple[Any, ...]:
    '''Convert a tool position to the bookmark offset used for focusing.

    Args:
        toolX: Tool X coordinate.
        toolY: Tool Y coordinate.

    Returns:
        tuple: Horizontal and vertical bookmark offsets.
    '''
    deltax = toolX - (-0.5)
    deltay = toolY - (-0.5)
    # the ratio is the ammount the viewer moves to center the node for each 0.5 units
    xscaled_delta = deltax * (55/0.5)
    yscaled_delta = deltay * (16.5/0.5)

    return xscaled_delta, yscaled_delta

# 
def focusOnTool(comp:Composition_, tool:Tool_, scalefactor: float = 0.5):
    '''Center the FlowView on a tool using a temporary bookmark.

    Args:
        comp: Fusion composition containing the tool.
        tool: Tool to focus.
        scalefactor (float): FlowView bookmark scale.
    '''
    flow:FlowView_ = comp.CurrentFrame.FlowView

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
    # for b in flow.GetBookmarkList().values():
    #     print(b.get("Name"))
    # bm = flow.GetBookmark("prismRefocus")
    # print(bm, " --> ",flow.GetPosTable(tool).values())
    flow.GoToBookmark('prismRefocus')

    last_item = bookmarks.popitem()
    flow.SetBookmarkList(bookmarks)
    # flow.DeleteBookmark('prismRefocus')

########################
    



################################
###        STATE DATA        ###


def setDefaultState(comp: Any) -> Any:
    '''Write and return Prism's default empty state data for a composition.

    Args:
        comp: Fusion composition receiving the data.

    Returns:
        str: Default serialized state data including its separator.
    '''
    defaultState = """{
    "states": [
        {
            "statename": "publish",
            "comment": "",
            "description": ""
        }
    ]
}_..._
"""
    try:
        comp.SetData("prismStates", defaultState)
        logger.debug("Saved the empty state data to the comp")
    except:
        logger.warning(f"ERROR: Unable to save default State Data to comp: {comp}")

    return defaultState



def sm_saveStates(comp: Any, buf:str):
    '''Save serialized Prism states on a composition.

    Args:
        comp: Fusion composition receiving the data.
        buf (str): Serialized state data.
    '''
    try:
        prismdata = comp.GetData("prismStates")
        importPaths = prismdata.partition("_..._")[2] if prismdata else ""
        comp.SetData("prismStates", buf + "_..._" + importPaths)
        logger.debug("Saved the state data to the comp.")
    except:
        logger.warning(f"ERROR: Unable to save State Data to comp: {comp}")


def sm_saveImports(comp: Any, importPaths: str):
    '''Replace serialized import paths in the composition's Prism state data.

    Args:
        comp: Fusion composition receiving the data.
        importPaths (str): Serialized import paths.
    '''
    prismdata = comp.GetData("prismStates")
    if not prismdata:
        prismdata = setDefaultState(comp)

    prismdata = prismdata.partition("_..._")[0] + "_..._" + importPaths.replace("\\\\", "\\")
    comp.SetData("prismStates", prismdata)


def sm_readStates(comp: Any) -> str:
    '''Read serialized Prism states, initializing empty state data if needed.

    Args:
        comp: Fusion composition containing the data.

    Returns:
        str: The state-data portion before the import-path separator.
    '''
    try:
        prismdata = comp.GetData("prismStates")
        if not prismdata:
            logger.debug("Prism State Data does not exist.")
            prismdata = setDefaultState(comp)

        return prismdata.split("_..._")[0]
    
    except:
        logger.warning(f"ERROR:  Unable to read State Data from comp: {comp}")
        defaultData = setDefaultState(comp)
        return defaultData.split("_..._")[0]


#	Gets called from SM to remove all States
def sm_deleteStates(comp: Any):
    '''Replace composition state data with Prism's empty default.

    Args:
        comp: Fusion composition to update.
    '''
    #	Sets the states datablock to empty default state
    setDefaultState(comp)


#   Called from Media Ingest and Dependencies
def getImportPaths(comp: Any) -> Any:
    '''Read the serialized import paths stored after Prism's state separator.

    Args:
        comp: Fusion composition containing the data.

    Returns:
        str or bool: Serialized import paths, or False when unavailable.
    '''
    prismdata = comp.GetData("prismStates")
    if not prismdata:
        return False

    parts = prismdata.split("_..._")
    if len(parts) < 2:
        return False

    importData = parts[1]

    return importData.strip() or False