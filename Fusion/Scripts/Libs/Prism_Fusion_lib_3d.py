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


##  THIS IS A LIBRARY FOR 3D FUNCTIONS FOR THE FUSION PRISM PLUGIN  ##
	
import time
import pyautogui
from typing import TYPE_CHECKING, Any

import BlackmagicFusion as bmd

import Libs.Prism_Fusion_lib_Fus as Fus
import Libs.Prism_Fusion_lib_Helper as Helper


if TYPE_CHECKING:
    from StateManagerNodes.fus_Legacy3D_Import import Legacy3D_ImportClass
else:
    Tool_ = Any
    Composition_ = Any
    FlowView_ = Any
    Fusion_ = Any
    Legacy3D_ImportClass = Any
    Input_ = Any
    Output_ = Any

    
from Prism_Fusion_Logger import getLogger
logger = getLogger("LIB 3D")



###################################
########   SCENE HELPERS   ########

def createUsdScene(plugin: Any, origin: Any, UUID: Any):
    '''Connect a USD Loader to a new uMerge and uRenderer.

    Args:
        plugin: Fusion plugin providing the current composition.
        origin: The Prism state requesting the scene.
        UUID (str): UID of the existing USD Loader.
    '''

    comp = plugin.getCurrentComp()
    flow = comp.CurrentFrame.FlowView

    #	Get uLoader node
    usdTool = Fus.getToolByUID(comp, UUID)

    # Add uMerge and uRender nodes
    uMerge = Fus.addToolParked(comp, "uMerge")
    uRender = Fus.addToolParked(comp, "uRenderer")

    # Connect Nodes
    uMerge.ConnectInput("SceneInput1", usdTool)
    uRender.ConnectInput("SceneInput", uMerge)

    #   Get position of the uLoader
    usdTool_x, usdTool_y = flow.GetPosTable(usdTool).values()

    #   Set positions relative to uLoader
    flow.SetPos(uMerge, usdTool_x + 2, usdTool_y)
    flow.SetPos(uRender, usdTool_x + 4, usdTool_y)


def create3dScene(plugin: Any, origin: Any, UUID: Any):
    '''Connect an imported 3D tool to a new Merge3D and Renderer3D.

    Args:
        plugin: Fusion plugin providing the current composition.
        origin: The Prism state requesting the scene.
        UUID (str): UID of the existing import tool.
    '''

    comp = plugin.getCurrentComp()
    flow = comp.CurrentFrame.FlowView


    #	Get uLoader node
    fbxTool = Fus.getToolByUID(comp, UUID)

    # Add uMerge and uRender nodes
    merge3d = Fus.addToolParked(comp, "Merge3D")
    render3d = Fus.addToolParked(comp, "Renderer3D")

    # Connect Nodes
    merge3d.ConnectInput("SceneInput1", fbxTool)
    render3d.ConnectInput("SceneInput", merge3d)

    #   Get position of the uLoader
    fbxTool_x, fbxTool_y = flow.GetPosTable(fbxTool).values()

    #   Set positions relative to uLoader
    flow.SetPos(merge3d, fbxTool_x + 2, fbxTool_y)
    flow.SetPos(render3d, fbxTool_x + 4, fbxTool_y)


abc_options = {
    "Points": True,
    "Transforms": True,
    "Hierarchy": False,
    "Lights": True,
    "Normals": True,
    "Meshes": True,
    "UVs": True,
    "Cameras": True,
    "InvCameras": True,
    # "SamplingRate": 24
}


##################################
########   UI IMPORT      ########

def focusFusionDialog(fusion:Fusion_, msg:str, importFPS:float=24.0)->int:
    '''Prompt before automating Fusion's legacy 3D import dialog.

    Args:
        fusion: Fusion scripting object used to create the dialog.
        msg (str): Message explaining the import operation.
        importFPS (float): Initial Alembic sampling rate.

    Returns:
        tuple: Timeout in seconds and sampling rate; closing returns a timeout of -1.
    '''
    ui = fusion.UIManager
    disp = bmd.UIDispatcher(ui)

    spinner_value = 0  # Variable to store the spinner value
    samplingrate_value = 0

    screen_width, screen_height = pyautogui.size()

    center_x = screen_width // 2
    center_y = screen_height // 2
    width = 500

    dlg = disp.AddWindow({
        'WindowTitle': 'Legacy 3D Focus Window', 
        'ID': 'Legacy3DWin', 
        'Geometry': [center_x-(width*0.5), center_y, width, 180], 
        'Spacing': 0,},[
        
        ui.VGroup({
            'Spacing': 0,
            'MinimumSize': [400, 150]
            },[
            ui.Label({
                "ID": "Label", 
                "Text": f"\n {msg} !\n",
				"Alignment":{
					"AlignHCenter":True,
					"AlignVCenter":True,
				},
				"WordWrap":True,
            }),

            ui.HGroup({},[
                ui.HGap(1, 1),  # Spacer to push the button to the center horizontally
                ui.VGroup({},[
                    ui.HGroup({'Spacing': 5}, [
                            ui.Label({
                                'Text': 'SamplingRate: ',
                                'ToolTip': 'The FPS rate the Alembic should be sampled to.'}),
                            ui.DoubleSpinBox({'ID': 'SRSpinner', 'Value': importFPS, 'Minimum': 0.0, 'Maximum': 1000.0, 'SingleStep': 0.1, 'FixedSize': [50, 20],}),
                            ui.Label({'Text': 'secs'}),
                        ]),
                    ui.HGroup({'Spacing': 5}, [
                            ui.Label({
                                'Text': 'Timeout: ',
                                'ToolTip': 'The amount of time in seconds the import should wait before failing.'}),
                            ui.SpinBox({'ID': 'Spinner', 'Value': 60, 'Minimum': 0, 'Maximum': 600,'FixedSize': [50, 20],}),
                            ui.Label({'Text': 'secs'}),
                        ]),
                    ui.Button({
                        'ID': 'B',
                        'Text': 'START IMPORT',
                        'FixedSize': [200, 20], # Width x Height in pixels
                    }),
                ]),
                ui.HGap(1, 1),  # Spacer to push the button to the center horizontally
            ]),
        ]),
    ])

    itm = dlg.GetItems()

    # The window was closed
    def _func(ev: Any):
        '''Cancel the import when the dialog is closed.

        Args:
            ev: Fusion UI close event.
        '''
        nonlocal spinner_value
        nonlocal samplingrate_value
        spinner_value = -1
        disp.ExitLoop()
    dlg.On.Legacy3DWin.Close = _func

    def _func(ev: Any):
        '''Capture the import options and exit the dialog loop.

        Args:
            ev: Fusion UI button event.
        '''
        nonlocal spinner_value
        nonlocal samplingrate_value
        spinner_value = itm['Spinner'].Value  # Retrieve the spinner value
        samplingrate_value = itm['SRSpinner'].Value  # Retrieve the spinner value
        disp.ExitLoop()
    dlg.On.B.Clicked = _func

    dlg.Show()
    disp.RunLoop()
    dlg.Hide()

    return spinner_value, samplingrate_value


def doUiImport(fusion:Fusion_, formatCall:str, interval:float, filepath:str, timeoutsecs:int) -> bool:
    '''Trigger a Fusion import action and enter the file path through the UI.

    Args:
        fusion: Fusion scripting object.
        formatCall (str): Fusion utility action for the import format.
        interval (float): Delay between UI automation steps, in seconds.
        filepath (str): File path to enter in the import dialog.
        timeoutsecs (int): Maximum wait configured for imported tools.

    Returns:
        bool: Whether Fusion has selected tools after the import attempt.
    '''
    comp:Composition_ = fusion.GetCurrentComp()
    #Call the dialog
    fusion.QueueAction("Utility_Show", {"id":formatCall})
    time.sleep(interval)
    pyautogui.typewrite(filepath)
    time.sleep(interval)
    pyautogui.press("enter")
    time.sleep(interval)
    pyautogui.press("enter")
    time.sleep(interval)
    
    # Wait until file is imported
    elapsedtime = 0
    while len(comp.GetToolList(True))<0 and elapsedtime < timeoutsecs:
        loopinterval:float = 0.1
        elapsedtime += loopinterval
        time.sleep(loopinterval)
    if len(comp.GetToolList(True)) > 0:
        return True
    else:
        return False
    

def importFormatByUI(fusion:Fusion_, origin:Legacy3D_ImportClass, formatCall:str, filepath:str, global_scale:float, options:dict[str, Any] = None, interval:float = 0.5) -> Any:
    '''Prompt and automate a legacy Fusion 3D import.

    Args:
        fusion: Fusion scripting object.
        origin: Legacy 3D import state.
        formatCall (str): Fusion utility action for the import format.
        filepath (str): File to import.
        global_scale (float): Legacy scale argument retained by callers.
        options (dict or None): Alembic import preferences to apply.
        interval (float): Delay between UI automation steps, in seconds.

    Returns:
        bool: Whether selected tools were found after attempting the import.
    '''
    origin.stateManager.showMinimized()
    versionInfoPath = origin.core.getVersioninfoPath(
        origin.core.products.getVersionInfoPathFromProductFilepath(filepath)
    )
    impFPS = origin.core.getConfig("fps", configPath=versionInfoPath)
    comp:Composition_ = fusion.GetCurrentComp()
    flow:FlowView_ = comp.CurrentFrame.FlowView
    flow.Select(None)

    #Warning
    fString = "Importing this 3Dformat requires UI automation.\n\nPLEASE DO NOT USE THE MOUSE AFTER CLOSING THIS DIALOG UNTIL IMPORT IS DONE"
    #   Create a dialog to focus the fusion window and retrieves info from it.
    timeoutSecs, samplingrateValue = focusFusionDialog(fusion, fString, importFPS=impFPS)

    #Set preferences for the alembic import dialog
    if formatCall == "AbcImport" and isinstance(options, dict):
        current = fusion.GetPrefs("Global.Alembic.Import")
        new = current.copy()
        for key, value in options.items():
            if key in current:
                new[key] = value
            else:
                print("Invalid option %s:" % key)
            
            new["SamplingRate"] = samplingrateValue

        fusion.SetPrefs("Global.Alembic.Import", new)
    
    
    imported:bool = False

    if timeoutSecs > 0:
        imported = doUiImport(fusion, formatCall, interval, filepath, timeoutSecs)
    

    return imported


def importLegacyAbc(importPath:str, fusion:Fusion_, origin:Legacy3D_ImportClass)->bool:
    '''Import an Alembic scene through Fusion's legacy UI.

    Args:
        importPath (str): Alembic file path.
        fusion: Fusion scripting object.
        origin: Legacy 3D import state.

    Returns:
        bool: Whether selected tools were found after the import attempt.
    '''
    return importFormatByUI(
                            fusion=fusion, 
                            origin=origin, 
                            formatCall="AbcImport", 
                            filepath=importPath, 
                            global_scale=100, 
                            options=abc_options
                        )


def importLegacyFbx(importPath:str, fusion:Fusion_, origin:Legacy3D_ImportClass)->bool:
    '''Import an FBX scene through Fusion's legacy UI.

    Args:
        importPath (str): FBX file path.
        fusion: Fusion scripting object.
        origin: Legacy 3D import state.

    Returns:
        bool: Whether selected tools were found after the import attempt.
    '''
    return importFormatByUI(
                            fusion=fusion, 
                            origin=origin,  
                            formatCall="FBXImport", 
                            filepath=importPath,
                            global_scale=100
                        )


def createLegacy3DScene(origin:Legacy3D_ImportClass, comp:Composition_, flow:FlowView_, filename:str, toolData:dict[str, Any], stateUUID:str, initcoords:tuple[Any, ...]=tuple((0,0)))->bool:
    '''Register and position imported legacy 3D tools for a Prism state.

    Args:
        origin: Legacy 3D import state.
        comp: Fusion composition containing the imported tools.
        flow: The composition's FlowView.
        filename (str): Imported file name passed by the caller.
        toolData (dict): Prism product and version data for the tools.
        stateUUID (str): UID of the import state and its root tool.
        initcoords (tuple): Initial position for the imported root.

    Returns:
        list or bool: Imported tools, or False when no tools were imported.
    '''
    #   check if there was a merge3D in the import and where was it connected to
    importedTools:list[Tool_] = comp.GetToolList(True).values()
    isUpdate:bool = False
    positionedNodes:list[str] = []
    unsuccesfulConnections:list[str] = []
    # aggregateData = CompDb.loadPrismFileDb(comp)

    product = toolData["product"]
    version = toolData["version"]

    atx:float = initcoords[0] 
    aty:float = initcoords[1]

    #Set the position of the imported nodes relative to the previously active tool or last click in compView
    impnodes = [n for n in importedTools]
    if len(impnodes) > 0:
        # Find the rightmost tool
        rightmost_tool:Tool_ = impnodes[0]
        rightmost_x = flow.GetPosTable(rightmost_tool)[1]
        
        for tool in impnodes:
            tool_x = flow.GetPosTable(tool)[1]
            if tool_x > rightmost_x:
                rightmost_x = tool_x
                rightmost_tool = tool

        firstnode:Tool_ = rightmost_tool  # Use the rightmost tool as the reference
        firstnode.SetAttrs({'TOOLS_Name' : f"ROOT_{product}"})
        fstnx, fstny = flow.GetPosTable(firstnode).values()

        flow.GoToBookmark('3dImportBM')
        isUpdate, positionedNodes, unsuccesfulConnections = ReplaceBeforeImport(origin, comp, stateUUID, importedTools, firstnode)
        cleanbeforeImport(origin, stateUUID)

        # Reassign the State ID as the entry point node ID
        # This Has to be done after cleaning the scene so in case of update the old firstnode (which shares UID) is gone.
        firstnode.SetData("Prism_UUID", stateUUID)

        if isUpdate and len(positionedNodes)>0:
            atx, aty = flow.GetPosTable(firstnode).values()


        for tool in impnodes:
            thisToolData:dict = toolData.copy()
            # Give a UUID to every imported node 
            toolUID = Helper.createUUID()
            if tool.GetData("Prism_UUID"):
                toolUID = tool.GetData("Prism_UUID")
            else:
                tool.SetData("Prism_UUID", toolUID)
            thisToolData["toolName"] = tool.Name
            thisToolData["toolOrigName"] = tool.Name
            thisToolData["toolUID"] = toolUID
            thisToolData["stateUID"] = stateUUID
            thisToolData["tooltype"] = tool.GetAttrs('TOOLS_RegID')
            thisToolData["entryNode"] = {firstnode.Name : firstnode.GetData("Prism_UUID")}
            
            inputTools:list = [inpt.GetConnectedOutput().GetTool() for inpt in tool.GetInputList().values() if inpt.GetConnectedOutput()]
            if len(inputTools)>0:
                connectedNodesDict:dict= {}
                for t in inputTools:
                    tUID = Helper.createUUID()

                    if t.GetData("Prism_UUID"):
                        tUID = t.GetData("Prism_UUID")
                    else:
                        t.SetData("Prism_UUID", tUID)

                    connectedNodesDict[t.GetAttrs('TOOLS_Name')]=tUID
                
                thisToolData["connectedNodes"] = connectedNodesDict
            Fus.addToolData(tool, thisToolData)
            if not tool.Name in positionedNodes:
                x,y  = flow.GetPosTable(tool).values()
                newx = x+(atx-fstnx)
                newy = y+(aty-fstny)
                flow.SetPos(tool, newx-1, newy)

    ##########
   
    for t in importedTools:
        newName:str =  f"{t.GetAttrs('TOOLS_Name')}_{toolData.get('product')}_{version}"
        t.SetAttrs({'TOOLS_Name' : newName})

    origin.setName = "Import_" + toolData.get("product")
    
    # Re-center view on the creation coordinates.
    flow.GoToBookmark('3dImportBM')
    # flow.DeleteBookmark('3dImportBM')
    bookmarks = flow.GetBookmarkList()
    last_item = bookmarks.popitem()
    flow.SetBookmarkList(bookmarks)

    #   Deselect All
    flow.Select()

    # Reselect.
    objs:list[Tool_] = []

    #REPLACEMENT UP#
    stateTools:list[Tool_] = getToolsFromNodeList(comp, getStateNodesList(comp, stateUUID))
    for tool in stateTools:
        objs.append(tool)

    #   Select nodes in comp
    for o in objs:
        flow.Select(o)

    #Set result to True if we have nodes
    result:bool = len(importedTools) > 0

    if isUpdate and len(unsuccesfulConnections)>0:
        msg:str = "The Following connections were unsuccessful: \n"
        for connection in unsuccesfulConnections:
            msg += "\n" + connection

        msg += "\n if possible reconnect manually."
        origin.core.popup(msg, severity="info")

    if result:
        return impnodes
    else:
        return result


######################################
########   IMPORTED TOOLS     ########

def isNodeValid(origin: Any, handle: Any) -> bool:
    '''Accept a node handle for the legacy 3D object list.

    Args:
        origin: Legacy 3D import state.
        handle: Node record to validate.

    Returns:
        bool: Always True in the current implementation.
    '''
    return True


def cleanbeforeImport(origin:Legacy3D_ImportClass, stateUID:str):
    '''Delete the state's existing nodes and clear its object list.

    Args:
        origin: Legacy 3D import state.
        stateUID (str): UID identifying the state to clean.
    '''
    # if origin.nodes == []:
    #     return
    # nodes:list[dict] = []
    # for o in origin.nodes:
    #     nodes.append(getNode(o))

    origin.core.appPlugin.deleteNodes(stateUID)
    origin.nodes = []


def deleteTools(comp:Composition_, stateUID:str):
    '''Delete the composition tools associated with a legacy import state.

    Args:
        comp: Fusion composition containing the tools.
        stateUID (str): UID identifying the state.
    '''

    stateTools:list[Tool_] = getToolsFromNodeList(comp, getStateNodesList(comp, stateUID))
    for tool in stateTools:
        try:
            tool.Delete()
            if tool.GetData("Prism_UUID"):
                pass
                # CompDb.removeNodeFromDB(comp, "import3d", tool.GetData("Prism_UUID"), saveDB=False, aggregateData=aggregateData)

        except:
            logger.debug("Could not delete the tool.")
    

def getAllNodes(comp:Composition_) -> dict[str, Any]:
    '''Find composition tools carrying Prism UIDs and state data.

    Args:
        comp: Fusion composition to search.

    Returns:
        dict: Prism UIDs mapped to their Fusion tools.
    '''

    nodes: dict = {}
    for l in comp.GetToolList(False).values():
        uuid = l.GetData("Prism_UUID")
        tool_data = l.GetData("Prism_ToolData")

        if uuid and isinstance(tool_data, dict) and tool_data.get("stateUID"):
            nodes[uuid] = l

    return nodes


def getStateNodesList(comp:Composition_, stuid:str) -> list[str]:
    '''Find the Prism tool UIDs associated with an import state.

    Args:
        comp: Fusion composition to search.
        stuid (str): UID of the import state.

    Returns:
        list[str]: UIDs of tools belonging to the state.
    '''
    # Get a list of the state nodes UIDS
    tools: list[str] = []
    for l in comp.GetToolList(False).values():
        uuid = l.GetData("Prism_UUID")
        tool_data = l.GetData("Prism_ToolData")
        if uuid and tool_data and tool_data.get("stateUID") == stuid:
            tools.append(uuid)

    return tools


def getStateNodesOrigNameList(comp:Composition_, nodeUIDlist:list[str]) -> list[str]:
    '''Read stored original tool names for the supplied Prism UIDs.

    Args:
        comp: Fusion composition containing the tools.
        nodeUIDlist (list[str]): UIDs of tools to inspect.

    Returns:
        list[str]: Original names present in the tools' Prism data.
    '''
    nodes:dict = getAllNodes(comp)
    nodeNmLs:list[str] = []

    for nodeuid in nodeUIDlist:
        node:Tool_ = nodes.get(nodeuid)
        nodeData:dict = node.GetData('Prism_ToolData')
        if nodeData:
            toolorignm:str = nodeData.get("toolOrigName")
            if toolorignm:
                nodeNmLs.append(toolorignm)
    
    return nodeNmLs


def getToolsFromNodeList(comp:Composition_, nodeUIDlist:list[str]) -> list[Tool_]:
    '''Resolve Prism UIDs to Fusion tools, omitting missing UIDs.

    Args:
        comp: Fusion composition containing the tools.
        nodeUIDlist (list[str]): UIDs to resolve.

    Returns:
        list: The matching Fusion tools.
    '''
    nodes:dict = getAllNodes(comp)
    tools:list[Tool_] = []

    for nodeuid in nodeUIDlist:
        if (tool := nodes.get(nodeuid)):
            tools.append(tool)

    return tools


def ReplaceBeforeImport(origin:Legacy3D_ImportClass, comp:Composition_, stateUID:str, newtools:list[Tool_], sceneTool:Tool_)->tuple[bool, list[str], list[str]]:
    '''Reconnect and reposition replacement tools before removing old imports.

    Args:
        origin: Legacy 3D import state.
        comp: Fusion composition containing old and replacement tools.
        stateUID (str): UID of the existing import state.
        newtools (list): Newly imported Fusion tools.
        sceneTool: Root tool of the new scene.

    Returns:
        tuple: Update flag, positioned tool names, and failed connection descriptions.
    '''
    alldbnodes:dict = getAllNodes(comp)
    statenodesuids:list[str] = getStateNodesList(comp, stateUID)
    stateNodesNames:list[str] = getStateNodesOrigNameList(comp, statenodesuids)
    stateTools:list[Tool_] = getToolsFromNodeList(comp, statenodesuids)
    oldSceneTool:Tool_|None = None
    positionednodes:list[str] = []
    unsuccesfulconnections:list[str] = []
    if len(stateTools) < 1:
        return False, [], []
    if (oldSceneTool := alldbnodes.get(stateUID)):
        pass # using the walrus operator to assign the variable that would have been assigned inside the block
    
    else:
        return False, [], []
    # Match new to old tools.
    for newtool in newtools:
        toolType:str  = newtool.GetAttrs("TOOLS_RegID")
        if newtool == sceneTool or toolType == "Merge3D":
            continue

        oldtool:Tool_ = None
        if newtool.Name in stateNodesNames:
            for nodeuid in statenodesuids:
                node:Tool_ = alldbnodes.get(nodeuid)
                node_data:dict = node.GetData('Prism_ToolData') if node else None
                if node_data:
                    if newtool.Name == node_data.get("toolOrigName") and toolType == node_data.get("tooltype"):
                        for t in stateTools:
                            if t.GetData('Prism_UUID') == nodeuid:
                                oldtool = t
                                break
        
        # If there is a previous version of the same node.
        if oldtool:
            # check if it has valid inputs that are not part of previous import
            connectedInputList:list = [inpt for inpt in oldtool.GetInputList().values() if inpt.GetConnectedOutput()]
            for inpt in connectedInputList:
                input:Input_ = inpt
                connectedOutput:Output_ = input.GetConnectedOutput()
                inputName:str = input.Name
                connectedtool:Tool_ = connectedOutput.GetTool()
                # Avoid Keyframe nodes
                if not connectedtool.GetAttrs("TOOLS_RegID") =="BezierSpline":
                    # check to avoid a connection that breaks the incoming hierarchy that we are not reconnecting nodes that belong to the orig scene.
                    if not connectedtool.GetData('Prism_UUID') or not connectedtool.GetData('Prism_UUID') in statenodesuids:
                        # Merge is only supported for the Scene node.                        
                        connectionsuccess:bool = newtool.ConnectInput(inputName, connectedtool)
                        if not connectionsuccess and " " in inputName:
                            fixedName:str = inputName.replace(" ", ".") # some inputs convert "." to " "
                            try:
                                connectionsuccess = newtool.ConnectInput(fixedName, connectedtool)
                            except Exception as e:
                                logger.warning(e)
                        
                        if not connectionsuccess:
                            connectionstring:str = f"{connectedtool.Name} --> {newtool.Name}.{inputName}"
                            unsuccesfulconnections.append(connectionstring)
                            
            Fus.matchToolPos(comp, newtool, oldtool)
            positionednodes.append(newtool.Name)
    # Reconnect the 3D Scene.    
    if sceneTool.GetAttrs("TOOLS_RegID") == "Merge3D":
        if oldSceneTool.GetAttrs("TOOLS_RegID") == "Merge3D":
            mergednodes:list[Tool_] = []
            sceneinputs:list[Input_] = [input for input in oldSceneTool.GetInputList().values() if "SceneInput" in input.Name and input.GetConnectedOutput()]
            for input in sceneinputs:
                connectedOutput:Output_ = input.GetConnectedOutput()
                connectedtool:Tool_ = connectedOutput.GetTool()
                if not connectedtool.GetData('Prism_UUID') or not connectedtool.GetData('Prism_UUID') in statenodesuids:
                    mergednodes.append(connectedtool)
            if sceneTool.GetAttrs("TOOLS_RegID") == "Merge3D" and len(mergednodes) > 0:
                for mergednode in mergednodes:
                    # get empty inputs
                    newsceneinputs:list = [input for input in sceneTool.GetInputList().values() if "SceneInput" in input.Name and not input.GetConnectedOutput()]
                    # get the first of availible inputs.
                    input = newsceneinputs[0]
                    try:
                        sceneTool.ConnectInput(input.Name, mergednode)
                    except Exception as e:
                        logger.warning(e)
                    comp.UpdateViews()

    #   Gets to output tool and connection
    outConnections = oldSceneTool.GetOutputList()[1].GetConnectedInputs()

    for input in outConnections.values():
        inputName:str = input.Name
        connectedTool = input.GetTool()

        #   Connect if the tool exists
        if connectedTool:
            connectedTool.ConnectInput(inputName, sceneTool)
        ##  If the Root tool was being viewed in the viewer, it will not re-display it there.

    # Match positions.
    Fus.matchToolPos(comp, sceneTool, oldSceneTool)
    positionednodes.append(sceneTool.Name)
        
    return True, positionednodes, unsuccesfulconnections
