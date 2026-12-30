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


##  THIS IS A LIBRARY FOR HELPER FUNCTIONS FOR THE FUSION PRISM PLUGIN  ##
	

import os
import sys
import re
from datetime import datetime
import uuid
import hashlib
from ctypes import WinDLL
from contextlib import contextmanager
from typing import TYPE_CHECKING, Dict, Tuple, Any

if TYPE_CHECKING:
	from PrismCore import PrismCore


#   For Python Type Hints
FusionComp = Dict
Tool = Any
ToolOption = Any
Color = int
UUID = str
Toolname = str


from Prism_Fusion_Logger import getLogger
logger = getLogger("LIB HELPER")


##########################################
######   COMP UNOD/LOCK MANAGER   ########

@contextmanager
def LOCK_UNDO_BLOCK(comp: Any, undoName: str=None, lock: bool=True):
    '''Lock a composition and/or group edits into a Fusion undo action.

    This takes place of Fusion StartUndo/EndUndo & comp.Lock()/Unlock() blocks.

    Omit undoName for a lock-only block, or set lock=False for an undo-only
    block. An exception closes the undo group but leaves its edits undoable.
    Undo groups are not detected or coalesced when nested.

    Args:
        comp: Fusion composition to lock and/or edit.
        undoName (str or None): Name of the undo action.
        lock (bool): Lock the composition for the duration of the block.

    Yields:
        None.
    '''
    if lock:
        comp.Lock()
    try:
        if undoName is not None:
            comp.StartUndo(undoName)
        try:
            yield
        finally:
            if undoName is not None:
                comp.EndUndo()
    finally:
        if lock:
            comp.Unlock()


#################################
########   IDENTIFIERS   ########

def createUUID(simple:bool=False, length:int=8) -> str:
    '''Create a short identifier for a Prism Fusion item.

    Args:
        simple (bool): Use a month/day/hour/minute timestamp instead of a UUID.
        length (int): Number of hexadecimal characters to return for a UUID.

    Returns:
        str: The timestamp or shortened UUID-based identifier.
    '''
    #	Creates simple Date/Time UID
    if simple:
        # Get the current date and time
        now = datetime.now()
        # Format as MMDDHHMM
        uid = now.strftime("%m%d%H%M")

        logger.debug(f"Created Simple UID: {uid}")
    
        return uid
    
    #   Generate a 8 character UUID string
    else:
        uid = uuid.uuid4()
        #   Create a SHA-256 hash of the UUID
        hashObject = hashlib.sha256(uid.bytes)
        #   Convert the hash to a hex string and truncate it to the desired length
        shortUID = hashObject.hexdigest()[:length]

        logger.debug(f"Created UID: {shortUID}")

        return shortUID


##################################
########   DEPENDENCIES   ########

def getLatestPrismPythonDir(core:"PrismCore", prism_root:str) -> str:
    '''Find the Prism Python libraries directory for the installed Prism version.

    Args:
        core (PrismCore): Prism core providing the version.
        prism_root (str): Prism installation directory.

    Returns:
        str or None: The Python libraries directory, or None when not found.
    '''
    #   Get Prism Version and Convert to Int Tuple
    pVer_str = core.version.lstrip("v")
    pVer_int = tuple(map(int, pVer_str.split(".")))

    pythonlibs_dir = os.path.join(prism_root, "PythonLibs")

    if not os.path.isdir(pythonlibs_dir):
        logger.warning(f"ERROR:  PythonLibs directory not found: {pythonlibs_dir}")
        return None
    
    #   Prism Versions before 2.1.2
    if pVer_int <= (2, 1, 1):
        logger.debug("Resolving OIIO dir from Prism Ver < 2.1.2")

        version_dirs = []

        #   Walk PythonLibs Subdirs to Find Python Version Dir
        for name in os.listdir(pythonlibs_dir):
            fullPath = os.path.join(pythonlibs_dir, name)

            if not os.path.isdir(fullPath):
                continue

            #	Match folders like Python39, Python310, Python313, etc.
            match = re.match(r"Python(\d+)", name)
            if match:
                version_number = int(match.group(1))
                version_dirs.append((version_number, fullPath))

        if not version_dirs:
            logger.warning("ERROR:  No PythonXXX folders found in Prism PythonLibs.")
            return None
        
        #	Sort by Highest Version
        version_dirs.sort(key=lambda x: x[0], reverse=True)

        #	Return Highest Ver Path
        return version_dirs[0][1]

    #   Prism Versions After 2.1.1
    else:
        logger.debug("Resolving OIIO dir from Prism Ver > 2.1.1")

        return os.path.join(pythonlibs_dir, "Python3")


#	Fixes the DLL Issue with OpenImageIO in Fusion.
# 	It seems there is a conflict with Fusion's Libs and Prism's.
# 	This Force-loads the Prism OIIO DLL's into the Fusion Prism process before OIIO is Loaded.
def forcePrismOiioDlls(core:"PrismCore", prismRoot:str):
    '''Preload Prism's OpenImageIO DLLs before importing OpenImageIO.

    Args:
        core (PrismCore): Prism core providing the version.
        prismRoot (str): Prism installation directory.
    '''
    #	Path to the OpenImageIO Bin dir
    prismPythonDir = getLatestPrismPythonDir(core, prismRoot)

    if not prismPythonDir:
        logger.warning("ERROR: Aborting Force-load of OIIO DLL's.")
        return
    
    #	Build Paths and Insert Prism OIIO to System Path
    oiio_dir = os.path.join(prismPythonDir, "OpenImageIO",)
    bin_dir = os.path.join(oiio_dir, "bin")

    if oiio_dir not in sys.path:
        sys.path.insert(0, oiio_dir)

    #	Preload all DLLs in the Bin dir
    for f in os.listdir(bin_dir):
        if f.lower().endswith(".dll"):

            dll_path = os.path.join(bin_dir, f)

            try:
                WinDLL(dll_path)
                logger.debug(f"Force-loaded DLL: {dll_path}")

            except OSError as e:
                logger.warning(f"ERROR: Failed to Force-load DLL: {dll_path}")

    #	Test Import OIIO
    try:
        import OpenImageIO as oiio
        logger.debug("Force-load OIIO was successful")

    except Exception as e:
        logger.warning(f"ERROR: Failed to Force-load OIIO: {e}")


##################################
########   IMPORT DATA    ########

def getAovNamesFromAovDict(aovDict:list[Any]) -> list[Any]:
    '''Extract AOV names from Prism's list of AOV records.

    Args:
        aovDict (list): Records containing an ``aov`` key.

    Returns:
        list or None: The AOV names, or None if the records cannot be read.
    '''

    try:
        aovNames = []
        for aovItem in aovDict:
            aovNames.append(aovItem["aov"])
        return aovNames
    except:
        logger.warning(f"ERROR:  Unable to get AOV names from : {aovDict}")
        return None


def getFusLegalName(origName:str, check:bool=False) -> str:
    '''Configures name to conform with Fusion Restrictions.

    Args:
        origName (str): Nonempty name to validate or convert.
        check (bool): Return validation status instead of the converted name.

    Returns:
        str or tuple: The converted name or error string; in check mode,
        a success flag and message.
    '''

    # Check if the name starts with a number
    if origName[0].isdigit():
        if check:
            return False, "Name cannot start with a number."
        
        return "Error: Name cannot start with a number."

    # Check if the name contains only allowed characters
    if not re.match(r'^[A-Za-z0-9_\- .]*$', origName):
        if check:
            return False, "Name contains invalid characters."
        
        return "Error: Name contains invalid characters."

    newName = origName.replace(' ', '_')
    newName = newName.replace('.', '_')
    newName = newName.replace('-', '_')

    if check:
        logger.debug(f"Name is Fusion-legal: {newName}")
        return True, ""
            
    return newName


def convertToolDataToPrismData(toolData:dict[str, Any]) -> dict[str, Any]:
    '''Converts Data Stored in the tool to a Prism Context Structure.

    Args:
        toolData (dict): Prism data stored on a Fusion tool.

    Returns:
        dict: A copy with Prism context keys and Fusion-specific keys removed.
    '''

    pData = toolData.copy()

    if "mediaId" in toolData:
        pData["identifier"] = toolData["mediaId"]
    if "itemType" in toolData:
        pData["type"] = toolData["itemType"]

    delList = ["toolName", "nodeName", "stateUID", "toolUID", "aov", "channel", "fuseFormat",
               "filepath", "frame_start", "frame_end", "listType", "mediaId", "extension", "connectedNodes"]

    for delItem in delList:
        pData.pop(delItem, None)

    return pData


def compareVersions(origVerRecord:dict[str, Any], updateVerRecord:dict[str, Any]) -> Tuple[bool, str]:
    '''Compare version numbers and frame ranges for an update message.

    Args:
        origVerRecord (dict): Original tool version and frame range.
        updateVerRecord (dict): Replacement version and frame range.

    Returns:
        list: A changed flag and message data; on failure, ``[False, "ERROR"]``.
    '''

    try:
        #   Get original version
        origVer_str = origVerRecord["version"]
        # Convert to Int
        origVer_match = re.search(r'\d+', origVer_str)
        origVer_int = int(origVer_match.group()) if origVer_match else 0

        #   Get updated version
        updateVer_str = updateVerRecord["version"]
        # Convert to Int
        updateVer_match = re.search(r'\d+', updateVer_str)
        updateVer_int = int(updateVer_match.group()) if updateVer_match else 0

        #   Get frame ranges
        origFrameStart_int = int(origVerRecord['frame_start'])
        origFrameEnd_int = int(origVerRecord['frame_end'])
        origFramerange = f"{origFrameStart_int} - {origFrameEnd_int}"
        updateFramerange = f"{updateVerRecord['frame_start']} - {updateVerRecord['frame_end']}"

        #   Make name for update popup
        compareName = origVerRecord.get("mediaId")
        if "aov" in origVerRecord:
            compareName = compareName + f"_{origVerRecord['aov']}"
        if "channel" in origVerRecord:
            compareName = compareName + f"_{origVerRecord['channel']}"
   
        ## Compare versions - return a list with two items:
            #   a bool showing if there was an update
            #   a message as a list with two items:
                #   the name of the media being compared
                #   the result of the comparison

        #   If versions are the same
        if origVer_int == updateVer_int:
            
            #   If frame ranges are the same
            if origFramerange == updateFramerange:
                return [False, [f"{compareName}:", "  No Changes"]]

            #   If frame ranges different
            else:
                return [True, [f"{compareName}:", f"updated {origVer_str} frameRange ({origFramerange}-{updateFramerange})"]]

        #   Versions are different
        else:
            return [True, [f"{compareName}:", f"{origVer_str} ({origFramerange})  -->  {updateVer_str} ({updateFramerange})"]]

    except Exception as e:
        logger.warning(f"ERROR: Unable to make version update message - {e}")
        return [False, "ERROR"]


#################################
########   PATHS         ########

def getCompKey(path: str) -> str:
    '''Normalize a comp path so it can be compared.

    Args:
        path (str): Comp file path.

    Returns:
        str: The normalized path, or an empty string without a path.
    '''

    return os.path.normcase(os.path.normpath(path)) if path else ""


#################################
########   PRODUCT BROWSER  #####

####	This is cover a small bug in Prism 2.1.5 -- Maybe can be removed in future versions
####	The calls are from fus_Object3d_Import.py, fus_USD_Import.py, fus_Legacy3D_Import.py
def selectInProductBrowser(core:"PrismCore", productBrowser: Any, importPath: str):
    '''Preselect an imported product version in Prism's Product Browser.

    Prism can discard its own navigation target while a shot list is still
    loading. These targets are applied once the product and version lists load.

    Args:
        core: Prism core.
        productBrowser: Product Browser that has not been executed yet.
        importPath (str): Currently imported product file.
    '''

    if not importPath:
        return

    data = core.paths.getCachePathData(importPath)
    if not data.get("product"):
        return

    productBrowser.identifierToSelect = data["product"]
    productBrowser.versionToSelect = data.get("version")


#################################
########  IMPORT VERSIONS  ######

def replaceImportVersionCheck(core:"PrismCore", newCheck: Any):
    '''Use another function for Prism's scene-open import version check.

    Args:
        core: Prism core.
        newCheck: Function accepting the optional sanity check settings.
    '''

    sanities = core.sanities
    for check in sanities.checksToRun["onSceneOpen"]["checks"]:
        if check["function"] == sanities.checkImportVersions:
            check["function"] = newCheck


def getOutdatedImports(core:"PrismCore") -> list[Any]:
    '''Get the import states which are not using the latest version.

    Args:
        core: Prism core.

    Returns:
        list: Tuples of state item, current version name and latest version name.
    '''

    sm = core.getStateManager()
    outdated = []
    for state in getattr(sm, "states", []):
        if state.ui.listType != "Import" or not hasattr(state.ui, "checkLatestVersion"):
            continue

        versions = state.ui.checkLatestVersion()
        if not versions:
            continue

        current, latest = versions
        names = [current.get("version"), latest.get("version")]
        if not all(names) or names[0] == names[1]:
            continue

        paths = [state.ui.getImportPath(), latest.get("path")]
        names = [core.products.getMasterVersionLabel(p) if n == "master" else n for n, p in zip(names, paths)]
        outdated.append((state, *names))

    return outdated


def makeNewVersionsMsg(outdated: list[Any]) -> str:
    '''Format the popup text for imports with newer versions.

    Args:
        outdated (list): Tuples returned by getOutdatedImports().

    Returns:
        str: The popup message.
    '''

    msg = "For the following imports there is a newer version available:\n\n"
    for state, current, latest in outdated:
        msg += f"{state.text(0)}\n    current: {current}\n    latest: {latest}\n\n"

    return msg + "Please update the imports in the State Manager."
