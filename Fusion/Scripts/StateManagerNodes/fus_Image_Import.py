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


import os
import sys
import re
import subprocess
import inspect
from functools import wraps
from typing import TYPE_CHECKING, Union, Dict, Any, Tuple, Optional, Any


from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from PrismUtils.Decorators import err_catcher

import Libs.Prism_Fusion_lib_Fus as Fus
import Libs.Prism_Fusion_lib_Helper as Helper


if TYPE_CHECKING:
    from PrismCore import PrismCore
    from ProjectScripts.StateManager import StateManager
    from PreviewPlayer_GL import PreviewPlayer_GL
    from Prism_Fusion_Functions import Prism_Fusion_Functions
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
PixMap = Any


from Prism_Fusion_Logger import getLogger
logger = getLogger("IMAGE IMPORT")

#   Global Colors
COLOR_GREEN = (0, 130, 0)
COLOR_YELLOW = (200, 150, 0)
COLOR_ORANGE = (150, 100, 0)
COLOR_RED = (130, 0, 0)
COLOR_BLACK = (0, 0, 0, 0)
COLOR_WHITE = (255, 255, 255, 255)

#   Color names for beauty/color pass
COLORNAMES = ["color", 
              "beauty",
              "combined",
              "diffuse",
              "diffcolor",
              "diffusecolor"]

#   Width of State Thumbnail
STATE_THUMB_WIDTH = 270

#   Icon to be used for State
scriptDir = os.path.dirname(os.path.dirname(__file__))
STATE_ICON = os.path.join(scriptDir, "Icons", "Image.png")

#   Qt Item data naming
ITEM_ROLE_DATA = Qt.UserRole + 1
ITEM_ROLE_COLOR = Qt.UserRole + 2
ITEM_ROLE_CHECKBOX = Qt.UserRole + 3


def _batchStateSaves(func):
    '''Defer state saves until the outermost decorated operation finishes.

    Args:
        func: State method to run with batched saves.

    Returns:
        The wrapped state method.
    '''
    @wraps(func)
    def wrapped(self, *args, **kwargs):
        '''Run the wrapped method and flush any pending save at the outermost level.'''
        self._stateSaveDepth = getattr(self, "_stateSaveDepth", 0) + 1
        try:
            return func(self, *args, **kwargs)
        finally:
            self._stateSaveDepth -= 1
            if self._stateSaveDepth == 0 and getattr(self, "_stateSavePending", False):
                self._stateSavePending = False
                self.stateManager.saveImports()
                self.stateManager.saveStatesToScene()

    return wrapped


class Image_ImportClass(object):
    '''Manage imported image media, versions, AOVs, and Fusion Loader tools.

    API:
        setup initializes the state; imageImport imports or updates media.
        getStateProps provides the data saved by the State Manager.
    '''

    className = "Image_Import"
    listType = "Import"
    stateCategories = {"Import2d": [{"label": className, "stateType": className}]}

    def _saveState(self):
        '''Save imports and state data immediately or defer them to the batch.'''
        if getattr(self, "_stateSaveDepth", 0):
            self._stateSavePending = True
        else:
            self.stateManager.saveImports()
            self.stateManager.saveStatesToScene()


    @err_catcher(name=__name__)
    @_batchStateSaves
    def setup(
        self,
        state: Any,
        core: 'PrismCore',
        stateManager: 'StateManager',
        importPath: Optional[str]=None,
        stateData: Optional[dict[str, Any]]=None,
        settings: Optional[dict[str, Any]]=None,
    ) -> Optional[bool]:
        
        '''Initialize the image import state and restore or import media.

        Args:
            state: State Manager tree item.
            core: Prism core instance.
            stateManager: Owning State Manager.
            importPath (str): Optional media path to import.
            stateData (dict): Previously saved state settings, if present.
            settings (dict): Optional settings supplied for the import.

        Returns:
            bool or None: False if initialization is cancelled or fails; otherwise None.
        '''
        
        logger.debug("Initializing image import state", path=importPath, restored=stateData is not None)

        #   Checks if the ATTR Already Exists and Assigns if Not
        self.core: 'PrismCore' = getattr(self, "core", core)
        self.state = getattr(self, "state", state)
        self.stateManager: 'StateManager' = getattr(self, "stateManager", stateManager)
        self.fuseFuncts = getattr(self, "fuseFuncts", self.core.appPlugin)

        #   A new interactive import creates the chooser in callMediaWindow(), behind its popup.
        if stateData is not None or settings:
            self.createMediaChooser()

        self.stateMode = "Image_Import"
        self.taskName = ""
        self.setName = ""
        self.stateStatus = None
        self.aovStatus = None

        #   Gets color mode from DCC settings
        self.taskColorMode = self.fuseFuncts.taskColorMode
        if self.taskColorMode == "Disabled":
            self.cb_taskColor.setVisible(False)
        else:
            self.cb_taskColor.setVisible(True)
            self.populateTaskColorCombo()
        #   Get thumbnail size from DCC settings
        self.aovThumbWidth = self.fuseFuncts.aovThumbWidth
        #   Get sorting mode from DCC settings
        self.sortMode = self.fuseFuncts.sortMode
        #   Get use version update popup from DCC settings
        self.useUpdatePopup = self.fuseFuncts.useUpdatePopup

        #   State name stuff
        stateNameTemplate = "{entity}_{version}"
        self.stateNameTemplate = self.core.getConfig(
            "globals",
            "defaultImportStateName",
            configPath=self.core.prismIni,
        ) or stateNameTemplate
        self.e_name.setText(self.stateNameTemplate)
        
        #   Hide unused UI elements
        self.l_name.setVisible(False)
        self.e_name.setVisible(False)
        self.l_class.setVisible(False)

        #   Sets colors
        self.oldPalette = self.b_importLatest.palette()
        self.updatePalette = QPalette()
        self.updatePalette.setColor(QPalette.Button, QColor(*COLOR_ORANGE))
        self.updatePalette.setColor(QPalette.ButtonText, QColor(*COLOR_WHITE))

        font = self.l_curVersion.font()
        font.setBold(True)
        self.l_curVersion.setFont(font)

        font = self.l_latestVersion.font()
        font.setBold(True)
        self.l_latestVersion.setFont(font)


    ####   Do one of the following:     ####

        ##   1. Load State from Comp Data
        if stateData is not None:
            self.loadData(stateData)
            logger.debug("Loaded State from saved data")

            self.nameChanged()
            self.refresh()


        ##   2. If passed from FusFuncts. Receive importData via "settings" kwarg
        elif settings:
            comp = self.fuseFuncts.getCurrentComp()

            #   Create State UUID
            self.stateUID = Helper.createUUID()

            #   Check if there is Prism Data passed (from Orphaned Loaders)
            if "pData" in settings:
                #   Get ImportData from Settings
                self.importData = settings["pData"]

                #   Update State UUID
                updateData = {"stateUID": self.stateUID}

                for tool in settings["tools"]:
                    #   Update Loader
                    Fus.updateToolData(tool["loader"], updateData)

                    #   Get Connected Tools
                    connectedUIDs = Fus.getConnectedNodes(comp, tool["loader"])
                    for uid in connectedUIDs:
                        tool = Fus.getToolByUID(comp, uid)
                        Fus.updateToolData(tool, updateData)

                #   Make State Data
                result = self.makeImportData(self.importData)

            #   Just get the Prism Context Data
            else:
                self.importData = settings
                self.importLatest(refreshUi=False, selectedStates=False, setChecked=True)
        
            self.nameChanged()
            self.refresh()

            logger.debug("Created State from passed Settings")


        ##   3. Opens Media Popup to select import
        elif (
            importPath is None
            and stateData is None
            # and not createEmptyState
            and not settings
            and not self.stateManager.standalone
            ):

            #   Make new UID for State
            self.stateUID = Helper.createUUID()

            #   Open MediaChooser to get import
            requestResult = self.callMediaWindow()
            
            if requestResult == "Cancelled":
                logger.debug("Media Import cancelled")
                return False
            
            if requestResult == "Empty":
                return False
            
            if not requestResult:
                logger.warning("ERROR: Unable to Import Image from MediaBrowser.")
                self.core.popup("Unable to Import Image from MediaBrowser.")
                return False
        
            self.nameChanged()
            self.refresh()


        ##   4. If error
        else:
            logger.warning("ERROR: Unable to Import Image.")
            self.core.popup("Unable to Import Image.")
            return False
        

        getattr(self.core.appPlugin, "sm_import_startup", lambda x: None)(self)

        self.connectEvents()
        self.setToolTips()

        self._saveState()


    @err_catcher(name=__name__)
    def connectEvents(self):
        '''Connect the image import controls and AOV tree to their handlers.'''
        self.e_name.textChanged.connect(self.nameChanged)
        self.e_name.editingFinished.connect(self.stateManager.saveStatesToScene)
        self.cb_taskColor.currentIndexChanged.connect(lambda: self.setToolColor(self.cb_taskColor.currentText()))
        self.b_focusView.clicked.connect(self.focusView)
        self.b_selectTools.clicked.connect(self.selectTools)
        self.lw_objects.itemPressed.connect(self.onAovItemClicked)                              #   When AOV item clicked
        self.lw_objects.itemCollapsed.connect(self.onItemCollapsed)                             #   Recursively Collapse children
        self.lw_objects.itemCollapsed.connect(self.onItemExpanded)                              #   Recursively Expand children
        self.b_browse.clicked.connect(lambda: self.browse(setChecked=True))                     #   Select Version Button
        self.b_browse.customContextMenuRequested.connect(self.openFolder)                       #   RCL Select Version Button
        self.b_importLatest.clicked.connect(lambda: self.importLatest(refreshUi=True,
                                                                      selectedStates=True,
                                                                      setChecked=True))         #   Import Latest Button
        self.chb_autoUpdate.stateChanged.connect(self.autoUpdateChanged)                        #   Latest Checkbox
        self.b_importAll.clicked.connect(lambda: self.importAll(refreshUi=True))                #   Import All Button
        self.b_importSel.clicked.connect(self.importSelected)                                   #   Import Selected button
        self.b_refresh.clicked.connect(self.refresh)                                            #   Refresh Button



    #########################
    #                       #
    #       Wrapped         #
    #   Prism Functions     #
    #                       #
    #########################

    @err_catcher(name=__name__)
    def getVersionInfoPath(self, cachePath:dict) -> str:
        '''Get the VersionInfo filepath for a given cache path.

        Args:
            cachePath (dict[str, Any]): The cache path dictionary.

        Returns:
            str: The VersionInfo filepath.
        '''

        return self.core.getVersioninfoPath(
            self.core.mediaProducts.getMediaVersionInfoPathFromFilepath(cachePath)
            )
    

    @err_catcher(name=__name__)
    def getMasterVersionLabel(self, filepath:str) -> str:
        '''Get the master version label for a given version filepath.

        Args:
            filepath (str): The version filepath.

        Returns:
            str: The master version label.
        '''
        return self.core.mediaProducts.getMasterVersionLabel(filepath)
    

    @err_catcher(name=__name__)
    def getLatestVersion(self, context:dict, includeMaster:bool) -> dict:
        '''Get the latest version context from a given context.

        Args:
            context (dict[str, Any]): The context dictionary.
            includeMaster (bool): Whether to include the master version.

        Returns:
            dict[str, Any]: The latest version context.
        '''

        mediaProducts = self.fuseFuncts.core.mediaProducts
        return mediaProducts.getLatestVersionFromIdentifier(context, includeMaster=includeMaster)
    

    @err_catcher(name=__name__)
    def getQImageFromExrPath(self,
                             path: str,
                             width: int = None,
                             height: int = None,
                             channel: str = None,
                             allowThumb: bool = True,
                             regenerateThumb: bool = False
                             ) -> QImage:
        '''Get a QImage from an EXR image file.

        Args:
            path (str): The path to the EXR image file.
            width (int, optional): The desired width of the QImage.
            height (int, optional): The desired height of the QImage.
            channel (str, optional): The channel to extract from the EXR image.
            allowThumb (bool, optional): Whether to allow using a thumbnail.
            regenerateThumb (bool, optional): Whether to regenerate the thumbnail.

        Returns:
            QImage: The resulting QImage.
        '''

        return self.core.media.getQImageFromExrPath(path, width, height, channel, allowThumb, regenerateThumb)


    @err_catcher(name=__name__)
    def getQImageFromPath(self,
                          path: str,
                          width: int = None,
                          height: int = None,
                          colorAdjust: bool = False
                          ) -> QImage:
        '''Get a QImage from an image file.

        Args:
            path (str): The path to the image file.
            width (int, optional): The desired width of the QImage.
            height (int, optional): The desired height of the QImage.
            colorAdjust (bool, optional): Whether to apply color adjustment.

        Returns:
            QImage: The resulting QImage.
        '''
        
        return self.core.media.getQImageFromPath(path, width, height, colorAdjust)
    

    @err_catcher(name=__name__)
    def getFallbackQImage(self, big: bool=False) -> QImage:
        '''Get a fallback QImage from Core.

        Args:
            big (bool, optional): Whether to get a larger version of the fallback image.

        Returns:
            QImage: The resulting fallback QImage.
        '''
        return self.core.media.getFallbackQImage(big=big)


    @err_catcher(name=__name__)
    def getCurrentVersion(self) -> dict:
        '''Get the currently selected version from the media browser.

        Returns:
            dict[str, Any]: The currently selected version.
        '''
        try:
            self.mediaBrowser = self.fuseFuncts.mediaChooser.w_browser
            self.mediaPlayer = self.mediaBrowser.w_preview.mediaPlayer
            return self.mediaBrowser.getCurrentVersion()
        
        except Exception as e:
            logger.warning(f"ERROR:  Unable to get Current Version from Prism Functions:\n\n{e}")
    

    @err_catcher(name=__name__)
    def getAOVsFromVersion(self, version:dict) -> list:
        '''Get a list of AOVs for a given version.

        Args:
            version (dict[str, Any]): The version to get AOVs from.

        Returns:
            list[Any]: The list of AOVs.
        '''
        try:
            return self.core.mediaProducts.getAOVsFromVersion(version)
        except Exception as e:
            logger.warning(f"ERROR:  Unable to get AOVs from Prism Functions:\n\n{e}")


    @err_catcher(name=__name__)
    def getFilesFromContext(self, aovItem:dict) -> list:
        '''Get a list of all the image files for a given context.

        Args:
            aovItem (dict[str, Any]): The AOV item to get files from.

        Returns:
            list[Any]: The list of image files.
        '''
        try:
            return self.fuseFuncts.core.mediaProducts.getFilesFromContext(aovItem)
        except Exception as e:
            logger.warning(f"ERROR:  Unable to get Files from Prism Context Functions:\n\n{e}")


    @err_catcher(name=__name__)
    def getVideoDuration(self, filepath:str) -> int:
        '''Get the number of frames for a given video filepath.

        Args:
            filepath (str): The path to the video file.

        Returns:
            int: The number of frames in the video.
        '''
        try:
            return self.getVideoDuration_Fast(filepath)
        
        except Exception as e:
            logger.warning(f"ERROR:  Unable to get Video Duration from FFprobe, using Prism method:\n\n{e}")
            return self.getVideoDuration_Prism(filepath)


    @err_catcher(name=__name__)
    def getVideoDuration_Prism(self, filepath:str) -> int:
        '''Get the number of frames for a given video filepath using Prism native method.

        Args:
            filepath (str): The path to the video file.

        Returns:
            int: The number of frames in the video.
        '''
        try:
            return self.fuseFuncts.core.media.getVideoDuration(filepath)
        except Exception as e:
            logger.warning(f"ERROR:  Unable to get Video Duration from Prism Functions:\n\n{e}")


    @err_catcher(name=__name__)
    def getVideoDuration_Fast(self, filePath: str) -> int:
        '''Get the number of frames for a given video filepath using FFprobe.

        Args:
            filePath (str): The path to the video file.

        Returns:
            int: The number of frames in the video.
        '''
        ffprobePath = os.path.normpath(self.getFFprobePath())

        kwargs = {
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text":   True,
        }

        if sys.platform == "win32":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

        #   Execute Quick Method
        result = subprocess.run(
            [
                ffprobePath,
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=nb_frames",
                "-of", "default=nokey=1:noprint_wrappers=1",
                filePath
            ],
            **kwargs
        )

        #   Get Frames from Output
        frames = result.stdout.strip()

        #   If Quick Method didn't work, try Slower Fallback Method
        if frames == 'N/A' or not frames.isdigit():
            result = subprocess.run(
                [
                    ffprobePath,
                    "-v", "error",
                    "-select_streams", "v:0",
                    "-count_frames",
                    "-show_entries", "stream=nb_read_frames",
                    "-of", "default=nokey=1:noprint_wrappers=1",
                    filePath
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            frames = result.stdout.strip() 

        return int(frames)


    @err_catcher(name=__name__)
    def getFFprobePath(self) -> str:
        '''Returns the path to the FFprobe executable.

        Returns:
            str: The path to the FFprobe executable.
        '''
        module_file = inspect.getfile(self.fuseFuncts.__class__)
        pluginDir = os.path.dirname(os.path.abspath(module_file))       

        return os.path.join(pluginDir, "thirdparty", "ffmpeg", "ffprobe.exe")



    #########################
    #                       #
    #         STATE         #
    #                       #
    #########################


    @err_catcher(name=__name__)                     #   NEEDED ???
    def setStateMode(self, stateMode: str):
        '''Set the state mode and update its UI label.

        Args:
            stateMode (str): Mode to display and save.
        '''
        self.stateMode = stateMode
        self.l_class.setText(stateMode)


    @err_catcher(name=__name__)
    def nameChanged(self, text: Optional[str]=None):
        '''Handles changes to the state name.

        Args:
            text (Optional[str]): The new name for the state. If None, a default name will be used.
        '''
        
        name = self.e_name.text()

        if text:
            name = text
        else:
            try:
                name = f"{self.importData['identifier']}__{self.importData['version']}"
            except Exception as e:
                name = text

        #   Set the name for the State list
        self.state.setText(0, name)
        #   Add icon to State name
        self.state.setIcon(0, QIcon(STATE_ICON))

        self._saveState()


    @err_catcher(name=__name__)
    @_batchStateSaves
    def browse(self, setChecked: bool=False):
        '''Opens the MediaChooser to select a version.

        Args:
            setChecked (bool): If True, will attempt to preserve the checked state of items.
        '''
        
        if setChecked:
            #   Get Currently Selected Item Data
            selItemData = self.getCheckedItemsData()

        #   Get the AOV items
        aovItems = self.getAllItems(useChecked=False, aovs=True)
        if aovItems:
            #   Get the MediaId of the first AOV item
            itemData = self.getItemData(aovItems[0])
            #   Call the MediaWindow with the MediaId
            self.callMediaWindow(itemData)

        else:
            #   Just call without a MediaId
            self.callMediaWindow()

        self.refresh()

        if setChecked:
            #   Search for Matching New Items to Set Checked
            for iData in selItemData:
                newItem = self.getMatchingItemFromData(iData)
                if newItem:
                    self.setItemChecked(newItem, "checked")
                    self.onCheckboxStateChanged(newItem)


    @err_catcher(name=__name__)
    def openFolder(self, pos: Any):
        '''Opens the folder containing the import path.

        Args:
            pos (Any): The position where the folder should be opened (not used in this implementation).
        '''

        path = self.getImportPath()
        if os.path.isfile(path):
            path = os.path.dirname(path)

        self.core.openFolder(path)


    @err_catcher(name=__name__)
    def getImportPath(self) -> str:
        '''Returns the current import path.

        Returns:
            str: The normalized import path if set, otherwise an empty string.
        '''

        path = getattr(self, "importPath", "")
        if path:
            path = os.path.normpath(path)

        return path


    @err_catcher(name=__name__)
    def setImportPath(self, path: str):
        '''Sets the current import path.

        Args:
            path (str): The new import path to set.
        '''

        self.importPath = path
        self.l_text_Current.setToolTip(path)
        self._saveState()


    @err_catcher(name=__name__)
    @_batchStateSaves
    def autoUpdateChanged(self, checked: bool):
        '''Handles changes to the auto-update setting.

        Args:
            checked (bool): The new state of the auto-update checkbox.
        '''

        self.w_importLatest.setVisible(not checked)

        try:
            if checked:
                curVersion, latestVersion = self.checkLatestVersion()
                if self.chb_autoUpdate.isChecked():
                    if (curVersion.get("version")
                        and latestVersion.get("version")
                        and curVersion["version"] != latestVersion["version"]
                        ):
                        self.importLatest(refreshUi=True, selectedStates=False)

            self._saveState()

        except Exception as e:
            logger.warning(f"ERROR:  AutoUpdate Change failed:\n\n{e}")


    @err_catcher(name=__name__)
    def runSanityChecks(self, cachePath: str) -> bool:
        '''Runs sanity checks on the import.

        Args:
            cachePath (str): The path to the cache to check.

        Returns:
            bool: True if all sanity checks pass, False otherwise.
        '''

        result = True

        if getattr(self.core.appPlugin, "hasFrameRange", True):
            result = self.checkFrameRange(cachePath)

        if not result:
            return False

        return True


    @err_catcher(name=__name__)
    def checkFrameRange(self, cachePath: str) -> bool:
        '''Checks if the frame range of the import matches the current scene.

        Args:
            cachePath (str): The path to the cache to check.

        Returns:
            bool: True if the frame range matches or is not applicable, False otherwise.
        '''

        try:
            versionInfoPath = self.getVersionInfoPath(cachePath)

            impFPS = self.core.getConfig("fps", configPath=versionInfoPath)
            curFPS = self.core.getFPS()
            if not impFPS or not curFPS or impFPS == curFPS:
                return True

            fString = (f"The FPS of the import doesn't match the FPS of the current scene:\n\n"
                    f"Current scene FPS: {curFPS}\n"
                    f"Import FPS:  {impFPS}")

            result = self.core.popupQuestion(
                fString,
                title="FPS mismatch",
                buttons=["Continue", "Cancel"],
                icon=QMessageBox.Warning,
            )

            if result == "Cancel":
                return False

            return True
        
        except Exception as e:
            logger.warning(f"ERROR:  Unable to Check Framerange:\n\n{e}")
            return False
   
    
    #########################
    #                       #
    #          UI           #
    #                       #
    #########################


    @err_catcher(name=__name__)
    def setToolTips(self):
        '''Describe the image import, selection, and AOV controls.'''
        tip = ("Sets the color of the\n"
               "Tools in the Fusion Comp")
        self.cb_taskColor.setToolTip(tip)

        tip = ("Centers the view of the State tools\n"
               "in the Node Graph.")
        self.b_focusView.setToolTip(tip)

        tip = "Selects all the State tools in the Comp"
        self.b_selectTools.setToolTip(tip)

        tip = "Opens the Media Browser to select a specific version"
        self.b_browse.setToolTip(tip)

        tip = ("Will import the latest version of the media.\n"
               "This includes all AOVs, layers, and channels")
        self.b_importLatest.setToolTip(tip)

        tip = ("Enables Auto-update function.\n\n"
               "This will automatically import/update to\n"
               "the most recent version of the media.")
        self.w_autoUpdate.setToolTip(tip)

        tip = ("Will import the currently viewed version of the media.\n"
               "This includes all AOVs, layers, and channels")
        self.b_importAll.setToolTip(tip)

        tip = ("Will import the currently selected AOVs, layers, and channels\n"
               "of the currently viewed version")
        self.b_importSel.setToolTip(tip)

        tip = ("Refreshes the UI\n"
               "Filepaths, version, thumbnails, statuses")
        self.b_refresh.setToolTip(tip)

        tip = ("AOV listing.\n\n"
               "This displays all the Media Identifier's AOVs,\n"
               "as well as layers, channels, and parts of\n"
               "EXRs.\n\n"
               "Checking an item allows for custom import with\n"
               "the Import Selected button.")
        self.lw_objects.setToolTip(tip)


    #   Creates the MediaChooser shared by all Image Import states
    @err_catcher(name=__name__)
    def createMediaChooser(self):
        '''Create the shared media chooser if it does not exist yet.'''
        if not self.fuseFuncts.mediaChooser:
            self.fuseFuncts.mediaChooser = ReadMediaDialog(self, self.core)
            self.fuseFuncts.mediaChooser.resize(1500, 800)


    #   Opens the Custom MediaBrowser window to choose import
    @err_catcher(name=__name__)
    def callMediaWindow(self, itemData: Any=None) -> Any:
        '''Open the media chooser and load the selected identifier or version.

        Args:
            itemData: Optional media context to navigate to initially.

        Returns:
            True on success, False on failure, or a cancellation or empty marker.
        '''
        with self.core.waitPopup(self.core, "Opening Media Browser..."):
            self.createMediaChooser()

            #   Sets objects
            self.mediaBrowser = self.fuseFuncts.mediaChooser.w_browser
            self.mediaPlayer = self.mediaBrowser.w_preview.mediaPlayer

            #   If passed itemData, navigate to the Media Item
            if itemData:
                try:
                    #   Navigate to the correct tab/table
                    self.mediaBrowser.navigateToEntity(itemData)
                    #   Get the item title
                    mediaId = (itemData.get("identifier")
                            or itemData.get("mediaId")
                            or itemData.get("displayName")
                            )

                    #   Find and select the Identifier
                    items = self.mediaBrowser.tw_identifier.findItems(
                        mediaId,
                        Qt.MatchFlag(Qt.MatchExactly & Qt.MatchCaseSensitive ^ Qt.MatchRecursive)
                        )

                    if items:
                        self.mediaBrowser.tw_identifier.setCurrentItem(items[0])
                except:
                    logger.debug("ERROR:  Unable to navigate to State's entity in the MediaBrowser")

        #   Connects clicked signal
        self.fuseFuncts.mediaChooser.mediaSelected.connect(lambda selResult: self.setSelectedMedia(selResult))
        #   Calls the MediaBrowser and receives result
        result = self.fuseFuncts.mediaChooser.exec_()

        #   If cancelled
        if result == QDialog.Rejected:
            return "Cancelled"
        
        #   If error
        if not self.selResult:
            return False

        #   Gets the result
        clicked = self.selResult[0]
        self.importData = self.selResult[1]

        #   Makes funct call based on what was clicked (Identifier or Version)
        if clicked == "version":
            currVersion = self.getCurrentVersion()
            result = self.makeImportData(currVersion)

        if clicked == "identifier":
            result = self.importLatest(refreshUi=False, selectedStates=False, setChecked=True)
               
        if not result:
            return False
        if result == "Empty":
            return result
        else:
            return True
        

    #   Sets the Selected Result from the MediaChooser
    @err_catcher(name=__name__)
    def setSelectedMedia(self, selResult: Any):        
        '''Store the selection emitted by the media chooser.

        Args:
            selResult: Selection type and media data from the chooser.
        '''
        self.selResult = selResult  # Save the selected media
        

    #   Refreshes UI, Thumbnails, and Tooltips
    @err_catcher(name=__name__)
    @_batchStateSaves
    def refresh(self):
        '''Refresh the AOV tree, status, thumbnail, and tooltips.'''
        self.updateAovChnlTree()
        self.updateUi()
        # self.createAovThumbs()                #   DISABLED WHILE THREADING NOT WORKING
        self.createStateThumbnail()
        self.refreshTips()


    #   Refreshes only the UI Text and Coloring (not Thumbnails)
    @err_catcher(name=__name__)
    @_batchStateSaves
    def updateUi(self):
        '''Refresh version labels and status, then save the state.'''
        versions = self.checkLatestVersion()

        if not versions:
            logger.debug("Skipped setting Latest Version Status")
            return

        if versions:
            curVersion, latestVersion = versions
        else:
            curVersion = latestVersion = ""

        if curVersion.get("version") == "master":
            filepath = self.getImportPath()
            curVersionName = self.getMasterVersionLabel(filepath)
        else:
            curVersionName = curVersion.get("version")

        if latestVersion.get("version") == "master":
            filepath = latestVersion["path"]
            latestVersionName = self.getMasterVersionLabel(filepath)
        else:
            latestVersionName = latestVersion.get("version")

        self.l_curVersion.setText(curVersionName or "-")
        self.l_latestVersion.setText(latestVersionName or "-")

        self.stateStatus = "error"

        if self.chb_autoUpdate.isChecked():
            if curVersionName and latestVersionName and curVersionName != latestVersionName:
                self.importLatest(refreshUi=False, selectedStates=False, setChecked=True)

            if latestVersionName:
                self.stateStatus = "ok"
        else:
            if (
                curVersionName
                and latestVersionName
                and curVersionName != latestVersionName
                and not curVersionName.startswith("master")
            ):
                self.stateStatus = "warning"
            else:
                if curVersionName and latestVersionName:
                    self.stateStatus = "ok"

        self.nameChanged()
        self.setStateColor()

        getattr(self.core.appPlugin, "sm_import_updateUi", lambda x: None)(self)

        self._saveState()


    ##   Set State Status Coloring based on statuses
    @err_catcher(name=__name__) 
    def setStateColor(self):
        '''Update the state and button colors from version and AOV status.'''
        #   Defaults
        statusColor = COLOR_BLACK
        tip = ""

        #   If either has a warning
        if self.stateStatus == "warning" or self.aovStatus == "warning":
            statusColor = COLOR_ORANGE
            tip = ("Version: Not Current\n"
                   "Loaders: Not Current")

        #   If not the Latest version is loaded
        if self.stateStatus == "warning" and self.aovStatus == "ok":
            statusColor = COLOR_YELLOW
            tip = ("Version: Higher Version is Available\n"
                   "Loaders: Loader has selected Version Loaded")
            
        #   If both are ok
        if self.stateStatus == "ok" and self.aovStatus == "ok":
            statusColor = COLOR_GREEN 
            tip = ("Version: Current\n"
                   "Loaders: Current")
            
        #   If there is an error such as missing Loader
        if self.stateStatus == "error" or self.aovStatus == "error":
            statusColor = COLOR_RED
            tip = "ERROR:  There may be missing Loaders in the Comp."

        #   Sets color and tooltip of the "Import Latest" button
        self.b_importLatest.setStyleSheet(f"QPushButton {{ background-color: rgb({', '.join(map(str, statusColor))}); }}")
        self.b_importLatest.setToolTip(tip)

        #   Used for StateManager State list coloring (left side)
        self.statusColor = QColor(*statusColor)
        self.stateManager.tw_import.repaint()


    #   Add color items to the combobox
    @err_catcher(name=__name__)
    def populateTaskColorCombo(self):
        '''Populate the task color selector with Fusion's configured colors.'''
        #   Clear existing items
        self.cb_taskColor.clear()

        try:
            # Loop through color dictionary and add items with icons
            for key in self.fuseFuncts.fusionToolsColorsDict.keys():
                name = key
                color = self.fuseFuncts.fusionToolsColorsDict[key]

                # Create a QColor from the RGB values
                qcolor = QColor.fromRgbF(color['R'], color['G'], color['B'])

                # Create icon with the color
                icon = self.fuseFuncts.create_color_icon(qcolor)
                self.cb_taskColor.addItem(QIcon(icon), name)

        except Exception as e:
            logger.warning(f"ERROR:  Unable to Load Color Combobox Colors:\n\n{e}")


    #   Populates the AOV tree and adds file data to each item
    @err_catcher(name=__name__)
    @_batchStateSaves
    def updateAovChnlTree(self):
        '''Rebuild the AOV and channel tree from the current import data.'''
        #   Setup UI
        self.lw_objects.setHeaderHidden(True)
        self.lw_objects.setMinimumHeight(350)

        #   Clear the list
        self.lw_objects.clear()
        #   Initialize the status icon
        self.lw_objects.setItemDelegate(statusColorDelegate(self.lw_objects))
        
        # Create a root item
        root_item = QTreeWidgetItem(self.lw_objects)
        mediaID = self.importData.get('identifier') or self.importData.get("mediaId")
        root_item.setText(0, f"{mediaID}_{self.importData['version']}")
        root_item.setExpanded(True)  # Expand the root item

        #   Add checkbox actions to item
        self.setupAovActions(root_item)

        # Dictionary to store file data
        basefile_dict = {}

        #   To capture if there are AOVs
        hasAOVs = False

        try:
            # Organize files by basefile
            for fileData in self.importData["files"]:
                basefile = fileData["basefile"]
                aov = fileData.get("aov", None)
                channel = fileData["channel"]
                frameRange = f"{fileData['frame_start']} - {fileData['frame_end']}"

                if basefile not in basefile_dict:
                    basefile_dict[basefile] = {"aov_items": {}, "channels": [], "frameRange": frameRange}
                
                if aov:
                    if aov not in basefile_dict[basefile]["aov_items"]:
                        basefile_dict[basefile]["aov_items"][aov] = []
                    basefile_dict[basefile]["aov_items"][aov].append(channel)
                else:
                    basefile_dict[basefile]["channels"].append(channel)
                
        except Exception as e:
            logger.warning(f"ERROR:  Unable to Configure Files by Basefile:\n\n{e}")
            return

        # Populate tree with grouped data
        for basefile, data in basefile_dict.items():
            try:
                # Add AOVs if they exist
                if data["aov_items"]:
                    #   Set if has AOVs
                    hasAOVs = True
                    #   Iterate through each AOV
                    for aov, channels in data["aov_items"].items():
                        aov_item = QTreeWidgetItem(root_item)
                        aov_item.setText(0, f"{aov}    (aov)    ({data['frameRange']})")
                        aov_item.setExpanded(True)

                        #   Add checkbox actions to item
                        self.setupAovActions(aov_item)

                        for channel in channels:
                            channel_item = QTreeWidgetItem(aov_item)
                            channel_item.setText(0, f"{channel}    (channel)")
                            channel_item.setExpanded(True)

                            # Find the corresponding fileData for this channel
                            correct_fileData = next(
                                (f for f in self.importData["files"]
                                if f["basefile"] == basefile and f.get("aov") == aov and f["channel"] == channel),
                                None
                            )

                            if correct_fileData:
                                #   Store fileData in tree item
                                self.setItemData(channel_item, correct_fileData)

                            #   Add checkbox actions to item
                            self.setupAovActions(channel_item)

                # If no AOVs, list channels directly under the root
                for channel in data["channels"]:
                    channel_item = QTreeWidgetItem(root_item)
                    channel_item.setText(0, f"{channel}    (channel)")
                    channel_item.setExpanded(True)

                    # Find the corresponding fileData for this channel
                    correct_fileData = next(
                        (f for f in self.importData["files"]
                        if f["basefile"] == basefile and f["channel"] == channel),
                        None
                    )

                    if correct_fileData:
                        #   Store fileData in tree item
                        self.setItemData(channel_item, correct_fileData)

                    #   Add checkbox actions to item
                    self.setupAovActions(channel_item)

            except Exception as e:
                logger.warning(f"ERROR:  Failed to Populate AOV List:\n\n{e}")
                return

        #   If there are no AOVs, add framerange under the MediaID
        if not hasAOVs:
            root_item.setText(0, f"{self.importData['identifier']}_{self.importData['version']}    ({data['frameRange']})")

        self.updateAovStatus()


    #   Adds Checkbox and Checkbox Selection Behavior
    @err_catcher(name=__name__)
    def setupAovActions(self, item: Any):
        '''Initialize an AOV item's flags and saved checkbox state.

        Args:
            item: AOV tree item to initialize.
        '''
        # Make item checkable
        item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)

        matchingData = self.getMatchingDataFromItem(item)
        if matchingData:
            checked = matchingData.get("stateChecked", None)
            if checked:
                self.setItemChecked(item, checked)
            else:
                self.setItemChecked(item, "unchecked")
        else:
            self.setItemChecked(item, "unchecked")

        self._updateParentCheckbox(item)


    #   Adds Shift Collapse/Expand Behavior
    @err_catcher(name=__name__)
    def onItemCollapsed(self, item: Any):
        '''Collapse descendants when Shift is held during a collapse.

        Args:
            item: Collapsed AOV tree item.
        '''
        if QApplication.keyboardModifiers() == Qt.ShiftModifier:
            self.recursivelyCollapse(item)

            
    @err_catcher(name=__name__)
    def onItemExpanded(self, item: QTreeWidgetItem):
        '''Expand descendants when Control is held during an expansion.

        Args:
            item (QTreeWidgetItem): Expanded AOV tree item.
        '''
        if QApplication.keyboardModifiers() == Qt.ControlModifier:
            self.recursivelyExpand(item)


    @err_catcher(name=__name__)
    def recursivelyCollapse(self, item: Any):
        '''Collapse all descendants of an AOV tree item.

        Args:
            item: Parent tree item.
        '''
        for i in range(item.childCount()):
            child = item.child(i)
            self.lw_objects.collapseItem(child)
            self.recursivelyCollapse(child)


    @err_catcher(name=__name__)
    def recursivelyExpand(self, item: Any):
        '''Expand all descendants of an AOV tree item.

        Args:
            item: Parent tree item.
        '''
        for i in range(item.childCount()):
            child = item.child(i)
            self.lw_objects.expandItem(child)
            self.recursivelyExpand(child)


    #   Adds checkbox selection behaviours
    @err_catcher(name=__name__)
    @_batchStateSaves
    def onAovItemClicked(self, item: Any, column: Any):
        '''Toggle an AOV item, propagate its check state, and refresh status.

        Args:
            item: Clicked tree item.
            column: Clicked tree column.
        '''
        #   Get current checked state
        current_checked = self.getItemChecked(item)
        #   Reverse the checked state
        new_checked = "unchecked" if current_checked == "checked" else "checked"

        #   Set the checkbox with new state
        self.setItemChecked(item, new_checked)

        #   Sets tree checkboxes based on selection
        self.onCheckboxStateChanged(item)

        #   Call the AOV coloring after toggling
        self.updateAovStatus()
        self.updateUi()

        self._saveState()
 

    #   Handles checkbox selection of the children and parents
    @err_catcher(name=__name__)
    def onCheckboxStateChanged(self, item: Any):
        '''Propagate an item's check state to its children and parents.

        Args:
            item: Changed AOV tree item.
        '''
        checked = self.getItemChecked(item)
        item.setData(0, ITEM_ROLE_CHECKBOX, checked)

        # Temporarily block signals to avoid recursion
        self.lw_objects.blockSignals(True)

        # Recursively apply the state to all child items
        self._toggleCheckbox(item, checked)

        # Update the parent check state
        self._updateParentCheckbox(item)

        # Re-enable signals
        self.lw_objects.blockSignals(False)


    @err_catcher(name=__name__)
    def _toggleCheckbox(self, item: Any, checked: bool):
        '''Apply a check state recursively to an item's descendants.

        Args:
            item: Parent tree item.
            checked: Check state to apply.
        '''
        for row in range(item.childCount()):
            child_item = item.child(row)
            self.setItemChecked(child_item, checked)

            # Recurse into the child's children
            self._toggleCheckbox(child_item, checked)


    @err_catcher(name=__name__)
    def _updateParentCheckbox(self, item: Any):
        '''Recalculate ancestor check states from their children.

        Args:
            item: Tree item whose parent should be updated.
        '''
        parent = item.parent()
        #   Stop at the root parent
        if not parent:
            return

        #   Find which children items are checked
        all_checked = all(parent.child(i).checkState(0) == Qt.Checked for i in range(parent.childCount()))
        any_checked = any(parent.child(i).checkState(0) == Qt.Checked for i in range(parent.childCount()))
        any_unchecked = any(parent.child(i).checkState(0) == Qt.Unchecked for i in range(parent.childCount()))
        any_partially = any(parent.child(i).checkState(0) == Qt.PartiallyChecked for i in range(parent.childCount()))

        #   Set parent's checkbox based on its children
        if all_checked:
            checked = Qt.Checked
        elif any_partially:
            checked = Qt.PartiallyChecked
        elif any_checked and any_unchecked:
            checked = Qt.PartiallyChecked
        else:
            checked = Qt.Unchecked

        self.setItemChecked(parent, checked)

        # Stop at the root parent
        if parent.parent():
            self._updateParentCheckbox(parent)


    @err_catcher(name=__name__)
    def getAllItems(self, useChecked: bool=False, aovs: bool=False) -> Any:
        '''Collect AOV tree items, optionally filtering to checked leaves.

        Args:
            useChecked (bool): Include only checked items.
            aovs (bool): Include only leaf items.

        Returns:
            list: Matching tree items.
        '''
        items = []

        def _recursiveCollect(item: Any):
            '''Collect matching items below the supplied tree item.'''
            isLeaf = item.childCount() == 0
            if (not aovs or isLeaf) and (not useChecked or self.getItemChecked(item)=="checked"):
                items.append(item)
            for i in range(item.childCount()):
                _recursiveCollect(item.child(i))

        # Iterate through top-level items
        for i in range(self.lw_objects.topLevelItemCount()):
            _recursiveCollect(self.lw_objects.topLevelItem(i))

        return items


    @err_catcher(name=__name__)
    def updateAovStatus(self):
        '''Compare checked AOVs with Fusion Loaders and update status colors.'''
        comp = self.fuseFuncts.getCurrentComp()

        try:
            #   Make Prism Loaders Cache
            prismloaders: dict = {
                prism_data.get("toolUID"): prismloader
                for prismloader in comp.GetToolList(False, "Loader").values()
                if (prism_data := prismloader.GetData("Prism_ToolData")) and prism_data.get("toolUID")
                }
            
        except Exception as e:
            logger.warning(f"ERROR:  Unable to get Prism Loaders from Comp:\n\n{e}")
            return

        aovStatuses = []

        #   Get All the UIDs of the State in the Comp
        try:
            stateUIDs = Fus.getUIDsFromStateUIDs(comp, self.stateUID, includeConn=False)
        except Exception as e:
            logger.warning(f"ERROR:  Unable to get State UIDs:\n\n{e}")
            return
        
        uidDataDict = {}

        for uid in stateUIDs:
            if uid in list(prismloaders.keys()):
                uidData:dict = prismloaders[uid].GetData('Prism_ToolData')

                if uidData:
                    uidDataDict[uid] = uidData

        #   Get All AOVs
        aovItems = self.getAllItems(aovs=True)

        for item in aovItems:
            try:
                #   Skip unchecked items
                if self.getItemChecked(item) != "checked":
                    self.setItemStatusColor(item, None)
                    continue

                id_match = False
                ver_match = False

                itemData = self.getItemData(item)
                if not itemData:
                    continue

                item_mediaId = itemData.get("identifier")
                item_aov = itemData.get("aov")
                item_channel = itemData.get("channel")
                item_version = itemData.get("version")

                #   Loop through preloaded uidDataDict
                for uid, uidData in uidDataDict.items():
                    mediaId = uidData.get("mediaId")
                    aov = uidData.get("aov")
                    channel = uidData.get("channel")
                    version = uidData.get("version")

                    if (
                        mediaId == item_mediaId and
                        (aov is None or aov == "" or aov == item_aov) and
                        (channel is None or channel == item_channel)
                    ):
                        id_match = True

                        if version == item_version:
                            ver_match = True
                            break

                #   Assign color based on match status
                if ver_match:
                    color = COLOR_GREEN
                    aovStatuses.append("ok")
                elif id_match:
                    color = COLOR_ORANGE
                    aovStatuses.append("warning")
                else:
                    color = COLOR_RED
                    aovStatuses.append("error")

                self.setItemStatusColor(item, color)

            except Exception as e:
                logger.warning(f"ERROR:  Failed to Update AOV Status:\n\n{e}")

        #   Determine Final Color Status
        if len(aovStatuses) == 0:
            self.aovStatus = "error"
        else:
            statusDict = {"error": 3, "warning": 2, "ok": 1}
            self.aovStatus = max(aovStatuses, key=lambda status: statusDict[status], default="ok")


    @err_catcher(name=__name__)                     #   TODO
    def refreshTips(self):
        '''Refresh the state thumbnail tooltip.'''
        self.setStateThumbToolTip()

    
    @err_catcher(name=__name__)                     #   TODO - add more data to tooltip
    def setStateThumbToolTip(self):
        '''Display the state UID in the thumbnail tooltip.'''
        tip = f"State UUID: {self.stateUID}"
        self.l_thumb.setToolTip(tip)


    #########################
    #                       #
    #       Thumbnails      #
    #                       #
    #########################


        #   Get QImage from Filepath or Fallback image
    @err_catcher(name=__name__)
    def getThumbImage(self, filePath: str, width: Optional[int]=None, height: Optional[int]=None, channel: Any=None, allowThumb: bool=True) -> Any:
        '''Load a thumbnail image or return the fallback image.

        Args:
            filePath (str): Image file path.
            width (int): Optional target width.
            height (int): Optional target height.
            channel: EXR channel to preview, if specified.
            allowThumb (bool): Allow an existing thumbnail for EXR files.

        Returns:
            The loaded or fallback QImage.
        '''
        fallbackImg = self.getFallbackQImage()

        try:
            if os.path.exists(filePath):
                ext = os.path.splitext(filePath)[1]

                if ext.lower() == ".exr":
                    thumbImage = self.getQImageFromExrPath(filePath,
                                                            width=width,
                                                            height=height,
                                                            channel=channel,
                                                            allowThumb=allowThumb
                                                            )

                else:
                    thumbImage = self.getQImageFromPath(filePath, width=width, height=height)

            else:
                logger.warning("ERROR:  Unable to create QImage - filepath does not exist")
                raise Exception
        
        except:
            logger.warning("ERROR:  Unable to create thumbnail from filepath.  Using fallback.")
            thumbImage = fallbackImg

        return thumbImage


    #   Gets Prism Fallback Image and Scales QImage
    @err_catcher(name=__name__)
    def getFallbackThumb(self, width: int) -> Any:
        '''Scale the fallback image and return it with its display dimensions.

        Args:
            width (int): Requested display width.

        Returns:
            The image, width, and height, or an empty string on load failure.
        '''
        try:
            fallbackQimage = self.getFallbackQImage()
        except:
            logger.warning("ERROR:  Unable to get Prism Fallback Thumbnail")
            return ""

        try:
            # Maintain aspect ratio: Calculate new height
            aspectRatio = fallbackQimage.height() / fallbackQimage.width()
            new_height = int(width * aspectRatio)

            # Scale the QImage to fill the QLabel's width while maintaining aspect ratio
            scaledQimg = fallbackQimage.scaled(STATE_THUMB_WIDTH,
                                                 new_height,
                                                 Qt.KeepAspectRatio,
                                                 Qt.SmoothTransformation
                                                 )

            logger.debug("Created scaled fallback thumbnail")
            return scaledQimg, width, new_height
        
        except:
            logger.warning("ERROR:  Unable to create Fallback Thumbnail")
            return fallbackQimage, width, width

    
    #   Creates State Thumbnail using threading
    @err_catcher(name=__name__)
    def createStateThumbnail(self):
        '''Display a fallback thumbnail and prepare the state preview image.'''
        if not hasattr(self, 'l_thumb'):
            logger.warning("ERROR: QLabel 'l_thumb' not found in UI")
            return
        
        #   Get Temp Fallback Thumbnail QImage
        temp_qImage, temp_width, temp_height = self.getFallbackThumb(STATE_THUMB_WIDTH)

        try:
            #   Apply the Scaled Pixmap
            pixMap = QPixmap.fromImage(temp_qImage)
            self.l_thumb.setPixmap(pixMap)
            self.l_thumb.adjustSize()
            self.l_thumb.setFixedHeight(temp_height)
            self.l_thumb.setFixedWidth(temp_width)
            self.l_thumb.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            #   Add a Border
            self.l_thumb.setStyleSheet("border: 1px solid gray;")
        except:
            logger.warning("ERROR:  Unable to set Temp State Thumbnail")
            return
    
        #   Get state thumb width constant
        thumb_width = STATE_THUMB_WIDTH

        try:
            #   Get child AOV items
            aovItems = self.getAllItems(aovs=True)

            #   Default to use Prism thumbnails
            beautyFilepath = None
            channel = None
            allowThumb = True

            #   Try and find beauty/color AOV
            for item in aovItems:
                itemData = self.getItemData(item)
                
                if itemData.get("aov") and any(color in itemData["aov"].lower() for color in COLORNAMES):
                    beautyFilepath = itemData["basefile"]

                    #   If user selected "All" in DCC settings use original image
                    if self.fuseFuncts.useAovThumbs == "All":
                        channel = itemData["channel"]
                        allowThumb = False

                    break

            if not beautyFilepath:
            # If no AOV match, try and find beauty/color channel
                for item in aovItems:
                    itemData = self.getItemData(item)
                    if any(color in itemData.get("channel", "").lower() for color in COLORNAMES):
                        beautyFilepath = itemData["basefile"]
                        
                        #   If user selected "All" in DCC settings use original image
                        if self.fuseFuncts.useAovThumbs == "All":
                            channel = itemData["channel"]
                            allowThumb = False

                        break


            # If still no match, use the first available file
            if not beautyFilepath:
                beautyFilepath = self.importData["files"][0]["basefile"]

        except:
            logger.warning("ERROR:  Unable to set State Thumbnail")
            return
        

        #####################################################################
        #   Threaded Call
        #
        #   Threading does not seem to work with
        #   Fusion and Python 3.13 right now.
        #   More testing needed.
        #
        # vvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvv

        # # Create thumb thread
        # self.createThumb_thread = ThumbnailThread(beautyFilepath,
        #                                           thumb_width,
        #                                           temp_height,
        #                                           channel,
        #                                           allowThumb,
        #                                           self.getThumbImage)

        # #   Connect the signal to update the QLabel when the thumbnail is ready
        # self.createThumb_thread.thumbnail_ready.connect(
        #         lambda img, h, w: self.updateThumbnail(self.l_thumb, img, h, w)
        #         )

        # print("STARTING THREAD")
        # print("Thread object:", self.createThumb_thread)
        # print("Is running before start:", self.createThumb_thread.isRunning())


        # #   Start the thread
        # self.createThumb_thread.start()

        # print("Is running after start:", self.createThumb_thread.isRunning())

        #   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
        #########################################################################


        ##########################################################################
        #
        #   Direct Call
        # vvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvv

        qimg = self.getThumbImage(beautyFilepath, thumb_width, temp_height, channel, allowThumb)
        self.updateThumbnail(self.l_thumb, qimg, temp_height, thumb_width)

        #   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
        #########################################################################




    ########################################################################
    ########################################################################
    #
    #   DISABLED WHILE THREADING IS NOT WORKING
    #
    # vvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvv

    #   Generates Thumbs for Each AOV Item with Threading
    # @err_catcher(name=__name__)
    # def createAovThumbs(self):
    #     if self.fuseFuncts.useAovThumbs == "Disabled":
    #         return

    #     #   Store list of active threads
    #     self.thumb_threads = []

    #     #   Get all child items from AOV list
    #     imageItems = self.getAllItems(aovs=True)

    #     for item in imageItems:
    #         #   Get data from item
    #         itemData = self.getItemData(item)

    #         #   Skip item if no data
    #         if not itemData:
    #             continue

    #         #   Get data items
    #         origFilePath = itemData.get("basefile")
    #         channel = itemData.get("channel")

    #         #   Get source file for thumb generation
    #         try:
    #             #   Use Prism thumbnail
    #             if self.core.media.getUseThumbnailForFile(origFilePath):
    #                 thumbPath = self.core.media.getThumbnailPath(origFilePath)
    #             else:
    #                 raise FileNotFoundError("Thumbnail not available")
    #         except FileNotFoundError:
    #             #   Use original thumbnail
    #             thumbPath = origFilePath

    #         #   Get width based on DCC settings
    #         width = self.aovThumbWidth

    #         # Load the original image to get its size
    #         orig_pixmap = QPixmap(thumbPath)
    #         if orig_pixmap.isNull():
    #             continue

    #         #   Get sizes
    #         orig_width = orig_pixmap.width()
    #         orig_height = orig_pixmap.height()
    #         height = int((width / orig_width) * orig_height) if orig_width else width

    #         #   Default to using Prism thumbnail
    #         path = thumbPath
    #         allowThumb = True

    #         #   If user selects All in DCC settings, use original image
    #         if self.fuseFuncts.useAovThumbs == "All":
    #             if channel and channel.lower() not in COLORNAMES:
    #                 path = origFilePath
    #                 allowThumb = False

    #         # Create thumbnail thread
    #         thumb_thread = ThumbnailThread(path,
    #                                        width,
    #                                        height,
    #                                        channel,
    #                                        allowThumb,
    #                                        self.getThumbImage)
    #         #   Store thread
    #         self.thumb_threads.append(thumb_thread)
    #         #   Connect thread finish
    #         thumb_thread.thumbnail_ready.connect(
    #                 lambda img, h, w: self.setThumbToolTip(self.l_thumb, img, h, w)
    #                 )

    #         #   Launch thread
    #         thumb_thread.start()
    

    #   Create html pixmap for AOV items
    # @err_catcher(name=__name__)
    # def setThumbToolTip(self, item, pixMap, new_height, new_width):
    #     try:
    #         if not item:
    #             logger.warning("ERROR: No AOV Item")
    #             return

    #         # Convert QPixmap to Base64
    #         byte_array = QByteArray()
    #         buffer = QBuffer(byte_array)
    #         buffer.open(QIODevice.WriteOnly)
    #         pixMap.save(buffer, "PNG")

    #         base64_data = byte_array.toBase64().data().decode()
    #         thumbTip = f'<img src="data:image/png;base64,{base64_data}" width="{new_width}"/>'

    #         #   Set Tool Tip
    #         item.setToolTip(0, thumbTip)

    #     except:
    #         logger.warning("ERROR:  Unable to set AOV thumb tooltip")

    #   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    #########################################################################
    #########################################################################



    #   Replace Placeholder Thumb with Generated Thumb
    @err_catcher(name=__name__)
    def updateThumbnail(self, item: Any, thumbImage: Any, new_height: int, new_width: int):
        '''Scale a thumbnail image and apply it to a label.

        Args:
            item: Label to update.
            thumbImage: QImage to display.
            new_height (int): Target height.
            new_width (int): Target width.
        '''

        try:
            #   Update QLabel with New Image and Resize
            pixMap = QPixmap.fromImage(thumbImage)

            pixMap = pixMap.scaled(
                new_width,
                new_height,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )

            item.setPixmap(pixMap)
            item.setFixedHeight(new_height)
            item.setFixedWidth(new_width)
            item.adjustSize()

        except:
            logger.warning("ERROR:  Unable to Update Thumbnail")




    #########################
    #                       #
    #         DATA          #
    #                       #
    #########################


    @err_catcher(name=__name__)
    def loadData(self, data: Any):
        '''Restore image import settings and notify Prism when loading finishes.

        Args:
            data (dict): Saved state and import data.
        '''
        self.importData = data

        if "statename" in data:
            self.e_name.setText(data["statename"])
        if "statemode" in data:
            self.setStateMode(data["statemode"])
        if "stateUID" in data:
            self.stateUID = data["stateUID"]
        if "taskname" in data:
            self.taskName = data["taskname"]
        if "setname" in data:
            self.setName = data["setname"]
        if "autoUpdate" in data:
            checked = eval(data["autoUpdate"])
            self.chb_autoUpdate.setChecked(checked)
            self.autoUpdateChanged(checked)
        if "taskColor" in data:
            idx = self.cb_taskColor.findText(data["taskColor"])
            if idx != -1:
                self.cb_taskColor.setCurrentIndex(idx)
        if "filepath" in data:
            data["filepath"] = getattr(
                self.core.appPlugin, "sm_import_fixImportPath", lambda x: x
            )(data["filepath"])
            self.setImportPath(data["filepath"])

        self.core.callback("onStateSettingsLoaded", self, data)


    @err_catcher(name=__name__)
    def makeImportData(self, context: str) -> Any:
        '''Build import data for a media version and its AOVs and channels.

        Args:
            context: Media version context.

        Returns:
            True on success, an empty marker when no version exists, or an
            empty dictionary when the base data cannot be built.
        '''
        if not context:
            logger.warning("ERROR: There are no Versions for this Media Identifier")
            self.core.popup("There are no Versions for this Media Identifier")
            return "Empty"
        
        comp = self.fuseFuncts.getCurrentComp()

        #   Get data from various sources
        aovDict = self.getAOVsFromVersion(context)

        # Remove '_thumbs' Directory from AOV List if it exists
        aovDict = [
            item for item in aovDict
            if item.get("aov") != "_thumbs"
            ]
       
        #	Get AOVs, which are sub-folders of the version
        versionDir = context["path"]
        mediaType = context["mediaType"]

        try:
            #   Make base dict
            importData = context
            importData["stateUID"] = self.stateUID
            importData["aovs"] = []
            importData["channels"] = []

            if "itemType" not in context:
                if "asset" in context:
                    importData["itemType"] = "asset"
                elif "sequence" in context or "shot" in context:
                    importData["itemType"] = "shot"
            
        except Exception as e:
            logger.warning(f"ERROR: Unable to make base importData dict: {e}")
            return {}

        files = []

        #   If there are Prism AOV's (for example not for 2d Renders)
        hasAOVs = bool(aovDict)

        #   Frame ranges are found per AOV, so they stay matched with their AOV
        dataItems = aovDict if hasAOVs else [importData]
        skippedAOVs = []

        for aovItem in dataItems:
            if hasAOVs:
                aovItem["mediaType"] = mediaType
                filesList = self.getFilesFromContext(aovItem)
                aov = aovItem["aov"]
            else:
                filesList = self.getFilesFromContext(importData)
                aov = None

            if not filesList:
                skippedAOVs.append(aov or versionDir)
                continue

            sources = self.getImportSource(versionDir, hasAOVs, sources=[aov] if hasAOVs else None)
            if not sources:
                skippedAOVs.append(aov or versionDir)
                continue

            sourceItem = sources[0]
            basefile = filesList[0]

            # Get File Extension
            extension = self.getImageExtension(importData, basefile)

            # Get Channels Names List
            channels = self.core.media.getLayersFromFile(basefile)  # Try Prism

            if not channels:
                channels = Fus.getEXRLayers(comp, basefile) #   Fallback to Fusion

            #   Match the layer names that are used to assign Loader channels
            channels = Fus.normalizeLayerNames(channels)

            #   Filter Out Alpha Passes
            channels = [ch for ch in channels if not (ch.endswith(".A") or ch == "A")]
            
            #   Assign Single Channel Images to RGB
            if len(channels) == 0:
                channels = ["RGB"]

            for channel in channels:
                # Create file dictionary
                fileDict = importData.copy()
                #   Add additional items
                fileDict["basefile"] = basefile
                fileDict["channel"] = channel
                fileDict["frame_start"] = sourceItem[1]
                fileDict["frame_end"] = sourceItem[2]

                # Add additional AOV-specific fields if applicable
                if hasAOVs:
                    fileDict.update({"aov": aov})

                #   Create UUID for each basefile
                fileDict["fileUID"] = Helper.createUUID()

                # Append to files list
                files.append(fileDict)

        if skippedAOVs:
            msg = "No media files found for:\n\n" + "\n".join(str(item) for item in skippedAOVs)
            logger.warning(f"ERROR: {msg}")
            self.core.popup(msg)

        if not files:
            return {}

        # Add the files to the importData
        importData["files"] = files
        self.setImportPath(files[0]["basefile"])

        #   Add additional data if exist
        importData["extension"] = extension

        if importData["mediaType"] in ["3drenders", "external"]:
            try:
                importData["aovs"] = self.getAovNamesFromAovDict(aovDict)
            except Exception as e:
                logger.warning(f"ERROR: Unable to get AOV names list: {e}")

        try:
            if "channel" in context:
                importData["channel"] = context["channel"]

            channels = Fus.getEXRLayers(comp, basefile)
            importData["channels"] = channels

        except Exception as e:
            logger.warning(f"ERROR: Unable to add channel data to importData: {e}")

        if "versionPaths" in context:
            importData["versionPaths"] = context["versionPaths"]

        if "redirect" in context:
            importData["redirect"] = context["redirect"]

        #   Set Global Data Object
        self.importData = importData

        return True


    #    Modified and combined version of Prism compGetImportSource() & compImportPasses()
    @err_catcher(name=__name__)
    def getImportSource(self, versionDir: str, usePasses: bool, sources: Any=None) -> Any:
        '''Find source paths and frame ranges under a media version directory.

        Args:
            versionDir (str): Version directory.
            usePasses (bool): Discover sources in AOV directories.
            sources (list or None): Only process these AOV directory names.

        Returns:
            list: Source path, first frame, and last frame for each source.
        '''
        sourceData = []

        if sources is not None:
            pass

        elif usePasses:
            #   Get AOV directories from version directory
            sources = [
                x
                for x in os.listdir(versionDir)
                if x[-5:] not in ["(mp4)", "(jpg)", "(png)"]
                and x != "_thumbs"
                and os.path.isdir(os.path.join(versionDir, x))
                ]

        else:
            #   Get souce
            sources = self.core.media.getImgSources(versionDir, getFirstFile=True)

        for source in sources:
            #   Make sure sourceDir is a directory
            sourcePath = os.path.join(versionDir, source)
            if not os.path.isdir(sourcePath):
                sourceDir = os.path.dirname(sourcePath)
            else:
                sourceDir = sourcePath

            #   Get sequence Data
            seqName, seqFiles = self.getSequenceData(sourceDir)
            baseFile = seqFiles[0]
            extension = self.getImageExtension(basefile=baseFile)

            #   Handle images sequence
            if len(seqFiles) > 1 and extension not in self.core.media.videoFormats:
                    firstFrame, lastFrame = self.core.media.getFrameRangeFromSequence(seqFiles, baseFile=baseFile)
                    filePath = os.path.join(versionDir, seqName).replace("\\", "/")
            #   Handle video files
            elif extension in self.core.media.videoFormats:
                filePath = os.path.join(sourceDir, baseFile).replace("\\", "/")
                duration = self.getVideoDuration(filePath)
                firstFrame = 1
                lastFrame = duration
            #   Handle single image stills
            else:
                filePath = os.path.join(sourceDir, baseFile).replace("\\", "/")
                firstFrame = 1
                lastFrame = 1

            sourceData.append([filePath, firstFrame, lastFrame])

        return sourceData
    

    @err_catcher(name=__name__)
    def getSequenceData(self, sourceDir: str) -> tuple[Any, ...]:
        '''Find the first media sequence in a directory or redirect.

        Args:
            sourceDir (str): Source directory.

        Returns:
            tuple: Sequence name and its files.
        '''
        #   Handle
        if self.getLinkedFilepath(sourceDir):
            files = self.getLinkedFilepath(sourceDir)

        else:
            files = os.listdir(sourceDir)

        #   Filter and get sequence Dict
        validFiles = self.core.media.filterValidMediaFiles(files)
        validFiles = sorted(validFiles, key=lambda x: x if "cryptomatte" not in os.path.basename(x) else "zzz" + x)

        seqDict = self.core.media.detectSequences(validFiles)
        seqName, seqFiles = next(iter(seqDict.items()))

        return seqName, seqFiles


    @err_catcher(name=__name__)
    def getLinkedFilepath(self, sourceDir: str) -> Any:
        '''Read the source directory's redirect file, if it exists.

        Args:
            sourceDir (str): Directory to inspect.

        Returns:
            list or None: Redirect contents in a list, or None without a redirect.
        '''
        redirectFile = os.path.join(sourceDir, "REDIRECT.txt")
        if os.path.exists(redirectFile):
            with open(redirectFile, "r") as rdFile:
                files = [rdFile.read()]
            return files
        else:
            return None


    @err_catcher(name=__name__)
    def getAovNamesFromAovDict(self, aovDict:list[Any]) -> list[Any]:
        '''Extract AOV names from media context entries.

        Args:
            aovDict (list): AOV context entries.

        Returns:
            list or None: AOV names, or None if extraction fails.
        '''
        try:
            aovNames = []
            for aovItem in aovDict:
                aovNames.append(aovItem["aov"])
            return aovNames
        except:
            logger.warning(f"ERROR:  Unable to get AOV names from : {aovDict}")
            return None


    @err_catcher(name=__name__)
    def setItemData(self, item: Any, data: Any):
        '''Store import data on an AOV tree item.

        Args:
            item: Tree item to update.
            data: Import data to store.
        '''
        item.setData(0, ITEM_ROLE_DATA, data)


    @err_catcher(name=__name__)
    def getItemData(self, item: Any) -> Any:
        '''Return the import data stored on an AOV tree item.

        Args:
            item: Tree item to read.
        '''
        return item.data(0, ITEM_ROLE_DATA)
    

    #   Sets item checkbox and saves it to the item data
    @err_catcher(name=__name__)
    def setItemChecked(self, item: Any, checked: bool):
        '''Set an AOV check state and persist it in the matching file data.

        Args:
            item: Tree item to update.
            checked: String or Qt check state to apply.
        '''
        if isinstance(checked, str):
            checked_str = checked
            checked_qt = self.strToQtChecked(checked)
        elif isinstance(checked, Qt.CheckState):
            checked_str = self.qtCheckedToStr(checked)
            checked_qt = checked
        else:
            checked_str = "unchecked"
            checked_qt = self.strToQtChecked("unchecked")

        #   Set the checkbox using Qt.checked
        item.setCheckState(0, checked_qt)
        #   Save to item's data as str
        item.setData(0, ITEM_ROLE_CHECKBOX, checked_str)

        #   Save checked to importData
        matching_fileData = self.getMatchingDataFromItem(item)
        if matching_fileData:
            matching_fileData["stateChecked"] = checked_str

        self._saveState()


    @err_catcher(name=__name__)
    def getItemChecked(self, item: Any) -> Any:
        '''Return an AOV item's stored check state as a string, if available.

        Args:
            item: Tree item to read.
        '''
        checked_raw = item.data(0, ITEM_ROLE_CHECKBOX)
        if not checked_raw:
            return None
        
        if isinstance(checked_raw, str):
            checked_str = checked_raw
            checked_qt = self.strToQtChecked(checked_raw)
        elif isinstance(checked_raw, Qt.CheckState):
            checked_str = self.qtCheckedToStr(checked_raw)
            checked_qt = checked_raw
        else:
            return None

        return checked_str
    

    @err_catcher(name=__name__)
    def qtCheckedToStr(self, checked_qt: bool) -> Any:
        '''Convert a Qt check state to its saved string representation.

        Args:
            checked_qt: Qt check state to convert.

        Returns:
            str: The corresponding check state string.
        '''
        if isinstance(checked_qt, Qt.CheckState):
            if checked_qt == Qt.Checked:
                checked_str = "checked"
            elif checked_qt == Qt.Unchecked:
                checked_str = "unchecked"
            elif checked_qt == Qt.PartiallyChecked:
                checked_str = "partial"

            return checked_str
        else:
            logger.warning("ERROR:  'Checked' is not a Qt check object" )
            return "Unchecked"


    @err_catcher(name=__name__)
    def strToQtChecked(self, checked_str: bool) -> Any:
        '''Convert a saved check state string to a Qt check state.

        Args:
            checked_str: Check state string to convert.

        Returns:
            The corresponding Qt check state, or an error marker for non-strings.
        '''
        if isinstance(checked_str, str):
            if checked_str == "checked":
                checked_qt = Qt.Checked
            elif checked_str == "unchecked":
                checked_qt = Qt.Unchecked
            elif checked_str == "partial":
                checked_qt = Qt.PartiallyChecked

            return checked_qt
        else:
            logger.warning("ERROR:  'Checked' is not a string.")
            return "UnChecked"


    @err_catcher(name=__name__)
    def setItemStatusColor(self, item: Any, color: Any):
        '''Store a status color on an AOV tree item.

        Args:
            item: Tree item to update.
            color: Color to store.
        '''
        item.setData(0, ITEM_ROLE_COLOR, color)


    @err_catcher(name=__name__)
    def getItemStatusColor(self, item: Any) -> Any:
        '''Return the status color stored on an AOV tree item.

        Args:
            item: Tree item to read.
        '''
        return item.data(0, ITEM_ROLE_COLOR)
    

    @err_catcher(name=__name__)
    def getCheckedItemsData(self) -> Any:
        '''Return import data for checked leaf items in the AOV tree.'''
        selItemData = []
        selItems = self.getAllItems(useChecked=True, aovs=True)
        if selItems:
            for item in selItems:
                iData = self.getItemData(item)
                if iData:
                    selItemData.append(iData)

        return selItemData


    @err_catcher(name=__name__)
    def getMatchingDataFromItem(self, item: Any) -> Any:
        '''Find the saved file entry corresponding to an AOV tree item.

        Args:
            item: Tree item containing a file UID.

        Returns:
            The matching file data, or None if no match exists.
        '''
        itemData = self.getItemData(item)
        if not itemData:
            return None
        
        itemUID = itemData["fileUID"]

        fData = self.importData["files"]

        for fileData in fData:
            if fileData["fileUID"] == itemUID:
                return fileData
        else:
            return None
        

    @err_catcher(name=__name__)
    def getMatchingItemFromData(self, Data: Any) -> Any:
        '''Find the first AOV leaf matching the supplied media context.

        Args:
            Data: Media fields to match.

        Returns:
            The matching tree item, or None if no match exists.
        '''
        keys = ["aov", "channel", "identifier", "itemType", 
                "mediaType", "project_name", "sequence", "shot", "asset", "type"]

        items = self.getAllItems(aovs=True)
        for item in items:
            iData = self.getItemData(item)

            match = True
            for key in keys:
                if key in Data and iData.get(key) != Data[key]:
                    match = False
                    break

            if match:
                return item  #  Return First Matching Item

        return None


    @err_catcher(name=__name__)
    def getImageExtension(self, context: Optional[str]=None, basefile: Optional[str]=None) -> Any:
        '''Get a lowercase media extension from a file path or context.

        Args:
            context: Optional media context containing an extension.
            basefile (str): Optional file path, preferred over the context.

        Returns:
            str or None: Extension, or None if it cannot be determined.
        '''
        try:
            if basefile:
                _, extension = os.path.splitext(basefile)

            elif context and "extension" in context:
                extension = context["extension"]

            else:
                raise Exception
                        
            return extension.lower()
            
        except:
            logger.warning("ERROR:  Unable to get Image Extension")
            return None



    #########################
    #                       #
    #       UTILITIES       #
    #                       #
    #########################


    #   Colors State Tools in the Comp
    @err_catcher(name=__name__)
    def setToolColor(self, color: str):
        '''Apply the selected task color to this state's Fusion tools.

        Args:
            color (str): Name in the Fusion tools color dictionary.
        '''
        comp = self.fuseFuncts.getCurrentComp()

        try:
            #   Get all Tool for the State
            stateTools = Fus.getToolsFromStateUIDs(comp, self.stateUID)

            # Colors the Loaders and wireless nodes
            if self.taskColorMode == "All Nodes":
                toolsToColor = stateTools

            #	Only colors the Loader nodes
            elif self.taskColorMode == "Loader Nodes":
                toolsToColor = []
                for tool in stateTools:
                    if tool.ID == "Loader":
                        toolsToColor.append(tool)
            else:
                logger.debug("Tool Coloring is Disabled")
                return

            #   Get rgb color from dict
            colorRGB = self.fuseFuncts.fusionToolsColorsDict[color]
            #   Color tool
            self.fuseFuncts.colorTools(toolsToColor, colorRGB)

            self._saveState()

        except Exception as e:
            logger.warning(f"ERROR:  Unable to Set Tool Color in Comp:\n\n{e}")


    #   Centers Flow View on Tool
    @err_catcher(name=__name__)
    def focusView(self):
        '''Focus the flow view on the first versioned tool for this state.'''
        comp = self.fuseFuncts.getCurrentComp()

        try:
            #   Get all Tool UIDs for the State
            uids = Fus.getUIDsFromStateUIDs(comp, self.stateUID)
            for uid in uids:
                #   Focus on the main Tool
                nData = Fus.getToolDataByUID(comp, uid)
                if nData["version"]:
                    self.fuseFuncts.sm_view_FocusStateTool(uid)
                    return

        except Exception as e:
            logger.warning(f"ERROR:  Unable to Focus Flowview on Tool:\n\n{e}")


    #   Selects all Tools of the State
    @err_catcher(name=__name__)
    def selectTools(self):
        '''Select this state's tools in the Fusion flow view.'''
        try:
            #   Get Fusion objects
            comp = self.fuseFuncts.getCurrentComp()
            flow = comp.CurrentFrame.FlowView
            #   All State Tool UIDS
            stateTools = Fus.getToolsFromStateUIDs(comp, self.stateUID)

            #   Select each Tool
            for tool in stateTools:
                flow.Select(tool)

        except Exception as e:
            logger.warning(f"ERROR:  Unable to Select State Tools in Flowview:\n\n{e}")



    #########################
    #                       #
    #       IMPORTING       #
    #                       #
    #########################


    @err_catcher(name=__name__)
    def imageImport(self, importData: Dict[str, Any], update: bool=False, path: Optional[str]=None, settings: Optional[dict[str, Any]]=None) -> Any:
        '''Run Prism callbacks and import image data into Fusion.

        Args:
            importData (dict): Media and file data to import.
            update (bool): Update argument supplied by Prism.
            path (str): Optional import path for callbacks and checks.
            settings (dict): Optional settings supplied by Prism.

        Returns:
            Whether the import proceeded, or None if it could not proceed.
        '''
        logger.debug("Importing image media", path=path, update=update)
        result = True
        if self.stateManager.standalone:
            return result

        fileName = self.core.getCurrentFileName()
        impFileName = path or self.getImportPath()
        impFileName = os.path.normpath(impFileName)

        kwargs = {
            "state": self,
            "scenefile": fileName,
            "importfile": impFileName,
        }
        result = self.core.callback("preImport", **kwargs)
        for res in result:
            if isinstance(res, dict) and res.get("cancel", False):
                return

            if res and "importfile" in res:
                impFileName = res["importfile"]
                if not impFileName:
                    return

        if not impFileName:
            self.core.popup("Invalid importpath:\n\n%s" % impFileName)
            return

        result = self.runSanityChecks(impFileName)
        if not result:
            return
        
        #   Add State Color to Data
        importData["toolColor"] = self.cb_taskColor.currentText()

        #   Execute import
        importResult = self.fuseFuncts.imageImport(self, importData, self.sortMode)

        if not importResult:
            result = None
            doImport = False
        else:
            result = importResult["result"]
            doImport = importResult["doImport"]

        if doImport:
            if result == "canceled":
                return False

        kwargs = {
            "state": self,
            "scenefile": fileName,
            "importfile": impFileName,
        }
        self.core.callback("postImport", **kwargs)

        # self.setImportPath(impFileName)
        self._saveState()

        #   Show version update popup if enabled
        if self.useUpdatePopup and result == "updated":
            updateMsgList = importResult["updateMsgList"]
            self.showUpdatePopup(updateMsgList)

        return doImport


    @err_catcher(name=__name__)
    def showUpdatePopup(self, updateMsgList: bool, parent: Any=None):
        '''Show a dialog listing import updates.

        Args:
            updateMsgList: Update message rows to display.
            parent: Optional parent widget.
        '''
        parent = parent or getattr(self.core, "messageParent", None)

        dialog = UpdateDialog(updateMsgList, parent)
        dialog.exec_()


    @err_catcher(name=__name__)
    @_batchStateSaves
    def importAll(self, refreshUi: bool=False):
        '''Import all image channels, applying the CryptoMatte preference.

        Args:
            refreshUi (bool): Refresh version status after importing.
        '''
        #   Make Copy of Import Data
        importData = self.importData.copy()

        #   Get File List
        files = importData["files"]

        #   Get Combine Setting from DCC Settings
        combineSetting = self.fuseFuncts.combineCrypto

        #   Default to False
        combineCrypto = False

        try:
            if combineSetting in ["Auto", "Prompt"]:
                crypto_seen = False
                filtered = []

                #   Itterate through Files
                for file in files:
                    #   Get Channel
                    channel = file["channel"]

                    #   Find Crypto in Channels
                    if re.search(r"crypto", channel, re.IGNORECASE):
                        if not crypto_seen:
                            filtered.append(file)
                            crypto_seen = True
                        else:
                            continue 

                    #   Add Pass
                    else:
                        filtered.append(file)

                #   If there are any Crypto Passes
                if crypto_seen:
                    #   Show Popup Question for Combine
                    if combineSetting == "Prompt":
                        text = ("CryptoMatte Passes Detected.\n\n"
                                "Would you like to Combine the CryptoMatte\n"
                                "passes into a Single Loader?")
                        title = "Combine CryptoMatte"
                        buttons = ["Yes", "No"]

                        result = self.core.popupQuestion(text, title=title, buttons=buttons)
                        if result == "Yes":
                            combineCrypto = True

                    #   Automatically Combine
                    elif combineSetting == "Auto":
                        combineCrypto = True

                    #   If Combine, change to Modified List
                    if combineCrypto:
                        importData["files"] = filtered
        except:
            combineCrypto = False

        #   Import all images (using Modified Channel data if combineCrypto)
        self.imageImport(importData)

        self.updateAovChnlTree()

        #   Get all items in the AOV list
        allItems = self.getAllItems()

        #   Only Check Imported Items
        if combineCrypto:
            #   Get Imported Channels
            imported_channels = set(f["channel"] for f in importData["files"])

            #   Itterate through Items
            for item in allItems:
                #   Get Item Data
                iData = self.getItemData(item)
                #   Get Matching Channel
                if iData and "channel" in iData:
                    channel_name = iData["channel"]
                    #   Set Checked
                    if channel_name in imported_channels:
                        self.setItemChecked(item, "checked")
                    else:
                        self.setItemChecked(item, "unchecked")

        #   Check all items
        else:
            for item in allItems:
                self.setItemChecked(item, "checked")

        self.updateAovChnlTree()

        if refreshUi:
            self.updateUi()

        #   Call the AOV coloring after toggling
        self.updateAovStatus()

        self._saveState()


    @err_catcher(name=__name__)
    @_batchStateSaves
    def importSelected(self, refreshUi: bool=True) -> bool:
        '''Import checked AOV and channel items.

        Args:
            refreshUi (bool): Refresh version status after importing.

        Returns:
            bool or None: False if no items are selected; otherwise None.
        '''
        importData = self.importData.copy()

        selItemData = []
        selItems = self.getAllItems(useChecked=True, aovs=True)

        if selItems:
            for item in selItems:
                iData = self.getItemData(item)
                if iData:
                    selItemData.append(iData)

            importData["files"] = selItemData

        else:
            self.core.popup("No items selected.")
            return False
        
        self.imageImport(importData)

        self.updateAovChnlTree()

        if refreshUi:
            self.updateUi()

        #   Call the AOV coloring after toggling
        self.updateAovStatus()

        self._saveState()


    @err_catcher(name=__name__)
    def checkLatestVersion(self) -> Any:
        '''Get current and latest version information and update path tooltips.

        Returns:
            tuple or None: Current and latest version data, or None on failure.
        '''
        try:
            path = self.getImportPath()
            curVerData = {"version": self.importData["version"], "path": path}

            latestVerDict = self.getLatestVersion(self.importData, includeMaster=True)
            lastestVerName = latestVerDict["version"]
            lastestVerPath = latestVerDict["path"]

            if latestVerDict:
                latestVersionData = {"version": lastestVerName, "path": lastestVerPath}
            else:
                latestVersionData = {}
            
            #   Sets tooltips
            curVerPath = curVerData["path"]
            self.l_text_Current.setToolTip(curVerPath)
            self.l_curVersion.setToolTip(curVerPath)

            latestVerPath = latestVersionData["path"]
            self.l_text_Latest.setToolTip(latestVerPath)
            self.l_latestVersion.setToolTip(latestVerPath)

            return curVerData, latestVersionData
        
        except:
            logger.debug("ERROR:  Unable to get Latest Version.")
            return None
    

    @err_catcher(name=__name__)
    @_batchStateSaves
    def importLatest(self, refreshUi: bool=True, selectedStates: bool=True, setChecked: bool=False) -> Any:
        '''Load the latest media version and import its selected or all items.

        Args:
            refreshUi (bool): Refresh status and thumbnail after importing.
            selectedStates (bool): Import checked items instead of all items.
            setChecked (bool): Restore matching checked items in the new version.

        Returns:
            True on success, False on failure, or the empty-version marker.
        '''
        importIdentifier = self.importData.copy()

        if setChecked:
            selItemData = self.getCheckedItemsData()

        keys_to_remove = [
            'stateUID', 'locations', 'extension', 'version', 'aovs', 'channels', 
            'files', 'statename', 'statemode', 'filepath', 'autoUpdate', 'taskname',
            'taskColor', 'aov', 'comment', 'date', 'source', 'user', 'username'
        ]
        
        # Remove unwanted keys to make Prism context
        for key in keys_to_remove:
            importIdentifier.pop(key, None)

        highestVer = self.getLatestVersion(importIdentifier, includeMaster=True)

        result = self.makeImportData(highestVer)

        if not result:
            return False
        
        if result == "Empty":
            return result
        
        self.updateAovChnlTree()

        if setChecked:
            for iData in selItemData:
                newItem = self.getMatchingItemFromData(iData)
                if newItem:
                    self.setItemChecked(newItem, "checked")
                    self.onCheckboxStateChanged(newItem)
                
        if selectedStates:
            self.importSelected(refreshUi=False)
        else:
            self.importAll(refreshUi=False)

        if refreshUi:
            self.updateAovStatus()
            self.updateUi()
            # self.createAovThumbs()            #   DISABLED WHILE THREADING NOT WORKING   
            self.createStateThumbnail()

        return True


    @err_catcher(name=__name__)
    def preDelete(self, item: Any):
        '''Offer to delete the Fusion Loaders associated with this state.

        Args:
            item: State item supplied by the deletion callback.
        '''
        comp = self.fuseFuncts.getCurrentComp()

        if not self.core.uiAvailable:
            action = "Yes"
        else:
            action = "No"

        #   Get all Tool UIDs for the State
        uids = Fus.getUIDsFromStateUIDs(comp, self.stateUID)
            
        if len(uids) > 0:
            text = "Do you want to Delete the Associated Loader(s)?"
            action = self.core.popupQuestion(text, title="Delete State", parent=self.stateManager)

        if action == "Yes":
            self.fuseFuncts.deleteToolsByUID(uids)
               

    @err_catcher(name=__name__)
    def getStateProps(self) -> Any:
        '''Update and return the import data saved by the State Manager.'''
        self.importData["statename"] = self.e_name.text()
        self.importData["statemode"] = self.stateMode
        self.importData["filepath"] = self.getImportPath()
        self.importData["autoUpdate"] = str(self.chb_autoUpdate.isChecked())
        self.importData["taskname"] = self.taskName
        self.importData["taskColor"] = self.cb_taskColor.currentText()


        return self.importData



    #########################
    #                       #
    #        CLASSES        #
    #                       #
    #########################


class ReadMediaDialog(QDialog):
    '''Select a media version or import the latest version of identifiers.'''

    mediaSelected = Signal(object)

    def __init__(self, state: 'Image_ImportClass', core: 'PrismCore'):
        super(ReadMediaDialog, self).__init__()
        self.state:QTreeWidgetItem = state
        self.stateManager:StateManager = self.state.stateManager
        self.fuseFuncts:Prism_Fusion_Functions = self.state.fuseFuncts
        self.core:PrismCore = core

        self.isValid = False
        self.chooserGlPlayer = None

        self.setupUi()


    @err_catcher(name=__name__)
    def setupUi(self):
        '''Build the media chooser and connect its selection controls.'''
        title = "Select Media"
        self.setWindowTitle(title)
        self.core.parentWindow(self)

        import MediaBrowser
        self.w_browser = MediaBrowser.MediaBrowser(core=self.core)
        self.w_browser.headerHeightSet = True

        player:PreviewPlayer_GL = self.w_browser.w_preview.mediaPlayer

        if (getattr(self.w_browser, "projectBrowser", None) is None
                and callable(getattr(player, "checkMediaTabActive", None))
                and callable(getattr(player, "onTabChanged", None))):
            self.chooserGlPlayer = player
            player.checkMediaTabActive = self.isVisible
            player.timer_cacheRescan.timeout.disconnect(player.checkRescan)
            # player.timer_cacheRescan.timeout.connect(self.checkChooserPreviewRescan)

        ##   Disconnect native function of showing versionInfo, and connect to import the version
        #   This is disabled unless the main code gets something connected to the ID table list widget
        # self.w_browser.tw_identifier.itemDoubleClicked.disconnect()
        self.w_browser.tw_identifier.itemDoubleClicked.connect(self.ident_dblClk)
        self.w_browser.lw_version.itemDoubleClicked.disconnect()
        self.w_browser.lw_version.itemDoubleClicked.connect(self.ver_dblClk)

        #   Disconnect native right-click-list and connect custom
        self.w_browser.tw_identifier.customContextMenuRequested.disconnect()
        self.w_browser.tw_identifier.customContextMenuRequested.connect(self.customRclList)

        #   Create main window
        self.lo_main = QVBoxLayout()
        self.setLayout(self.lo_main)

        #   Create bottom layout
        self.lo_bottom = QHBoxLayout()

        #   Add instructions label text to bottom
        instructionsText = ("      Double-click Identifier to Import Latest Version      --      "
                            "Double-click Version to Load Version into State     --     "
                            "Right-click Identifier to Import Multiple Items")
        l_instructions = QLabel(instructionsText)

        #   Add button box
        self.bb_main = QDialogButtonBox()
        self.bb_main.addButton("Import Selected", QDialogButtonBox.AcceptRole)
        ##  vvvvv    Disabled until functions added  vvvvvvvv    ##
        # self.bb_main.addButton("Import Custom", QDialogButtonBox.AcceptRole)
        # self.bb_main.addButton("Open Project Browser", QDialogButtonBox.AcceptRole)
        ##  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^   ##
        self.bb_main.addButton("Cancel", QDialogButtonBox.RejectRole)
        self.bb_main.clicked.connect(self.buttonClicked)

        # Add widgets to the bottom layout
        self.lo_bottom.addWidget(l_instructions)
        self.lo_bottom.addStretch()  # Expanding spacer
        self.lo_bottom.addWidget(self.bb_main)

        #   Add main Browser to window
        self.lo_main.addWidget(self.w_browser)
        # Add bottom layout to window
        self.lo_main.addLayout(self.lo_bottom)

        tip = ("Double-click Identifier to Load\n"
               "and Import the Latest Version.\n\n"
               "Right-click on multi-selected items\n"
               "to import the latest version of the multi-\n"
               "selected items.")
        self.w_browser.tw_identifier.setToolTip(tip)

        tip = ("Double-click Version to Load\n"
               "the Version into the State.")
        self.w_browser.lw_version.setToolTip(tip)

        tip = ("Single-selection:  load the selected version into the State.\n"
               "Multi-selection:  import the latest version of each Identifier")
        self.bb_main.setToolTip(tip)


    #   Handles the Show Event for the Dialog
    def showEvent(self, event):
        '''Resume the chooser preview when the dialog is shown.

        Args:
            event: Qt show event.
        '''
        super(ReadMediaDialog, self).showEvent(event)

        player = self.chooserGlPlayer

        if player:
            player.onTabChanged(0)
            if player.cacheRescanEnabled and player.MediaData.mediaFiles:
                player.timer_cacheRescan.start(player.rescanIntervalMs)


    #   Handles the Hide Event for the Dialog
    def hideEvent(self, event):
        '''Stop the chooser preview rescan when the dialog is hidden.

        Args:
            event: Qt hide event.
        '''
        super(ReadMediaDialog, self).hideEvent(event)

        player = self.chooserGlPlayer
        
        if player:
            player.timer_cacheRescan.stop()
            player.onTabChanged(0)


    #   Handles clicked buttons
    @err_catcher(name=__name__)
    def buttonClicked(self, button: Any):
        '''Handle the media chooser's import, browser, and cancel buttons.

        Args:
            button: Clicked button or selection action.
        '''
        if button == "select" or button.text() == "Import Selected":
            self.handelImportButton()
        elif button.text() == "Import Custom":
            self.core.popup("Not Yet Implemented")                                      #    TESTING
        elif button.text() == "Open Project Browser":                                   #   TODO
            self.reject()
            self.openProjectBrowser()
        elif button.text() == "Cancel":
            self.reject()  # Close the dialog with no selection
        else:
            self.reject()  # Close the dialog with no selection


    #   Handles if the Import Selected buton clicked
    def handelImportButton(self):
        '''Load the selected version or import multiple selected identifiers.'''
        selectedItems = self.w_browser.tw_identifier.selectedItems()

        if len(selectedItems) == 0:
            self.core.popup("No Items Selected")

        if len(selectedItems) == 1:
            data = self.w_browser.getCurrentSource()
            if not data:
                data = self.w_browser.getCurrentAOV()
                if not data:
                    data = self.w_browser.getCurrentVersion()
                    if not data:
                        data = self.w_browser.getCurrentIdentifier()

            if not data:
                msg = "Invalid version selected."
                self.core.popup(msg, parent=self)
                return
            
            selResult = ["version", data]

            self.mediaSelected.emit(selResult)
            self.accept()

        elif len(selectedItems) > 1:
            self.handleRclImport(selectedItems)


    #   Add custom RCL list to Identifier list
    @err_catcher(name=__name__)
    def customRclList(self, pos: Any):
        '''Show the import action for selected media identifiers.

        Args:
            pos: Context-menu position in the identifier tree.
        '''
        selectedItems = self.w_browser.tw_identifier.selectedItems()

        rcmenu = QMenu(self)

        importAct = QAction("Import into Comp", self)
        importAct.triggered.connect(lambda: self.handleRclImport(selectedItems))
        rcmenu.addAction(importAct)

        rcmenu.exec_(self.w_browser.tw_identifier.mapToGlobal(pos))


    #   Handle import from custom RCL
    @err_catcher(name=__name__)
    def handleRclImport(self, selectedItems: list[Any]):
        '''Import one selected identifier or create states for multiple items.

        Args:
            selectedItems (list): Selected identifier tree items.
        '''
        #   Close Dialogue
        self.reject()

        #   If single item, import directly in this state
        if len(selectedItems) == 1:
            self.ident_dblClk(selectedItems[0])
        #   If multiple items, call the import through the main plugin
        elif len(selectedItems) > 1:
            for item in selectedItems:
                iData = item.data(0, Qt.UserRole)
                self.fuseFuncts.addImportState(self.stateManager, "Image_Import", useUi=False, settings=iData)
        else:
            logger.debug("No Media Items Selected")


    #   Sends data back to the main code to import the latest version
    @err_catcher(name=__name__)
    def ident_dblClk(self, item: Any, column: Any=None):
        '''Select an identifier for latest-version import.

        Args:
            item: Identifier tree item.
            column: Optional column supplied by the signal.
        '''
        #   Get Item Data
        data = item.data(0, Qt.UserRole)

        #   Return if No Data or is a Group (folder)
        if not data or data.get("isGroup") is True:
            return

        selResult = ["identifier", item.data(0, Qt.UserRole)]

        self.mediaSelected.emit(selResult)
        self.accept() 


    #   Sends data back to main code to populate the version
    @err_catcher(name=__name__)
    def ver_dblClk(self, item: Any):
        '''Select the currently displayed media version for import.

        Args:
            item: Version item supplied by the signal.
        '''
        data = self.w_browser.getCurrentSource()

        if not data:
            data = self.w_browser.getCurrentAOV()
            if not data:
                data = self.w_browser.getCurrentVersion()
                if not data:
                    data = self.w_browser.getCurrentIdentifier()

        if not data:
            msg = "Invalid version selected."
            self.core.popup(msg, parent=self)
            return
        
        selResult = ["version", data]

        self.mediaSelected.emit(selResult)
        self.accept()  


    @err_catcher(name=__name__)
    def openProjectBrowser(self):
        '''Open the Libraries tab in Prism's Project Browser.'''
        self.core.projectBrowser()
        if self.core.pb:
            self.core.pb.showTab("Libraries")



#   For the AOV list colored icons
class statusColorDelegate(QStyledItemDelegate):
    '''Paint an AOV item's stored status color beside its normal content.'''

    def paint(self, painter: Any, option: Any, index: int):
        '''Paint the item and its optional status color indicator.

        Args:
            painter: Qt painter used for the item.
            option: Item painting options.
            index: Model index containing the status color.
        '''
        # Call the default painting method
        super().paint(painter, option, index)

        # Get the color from the item’s data
        color = index.data(ITEM_ROLE_COLOR)

        if color:
            # Ensure the color is a QColor object
            if isinstance(color, QColor):
                brush_color = color
            else:
                brush_color = QColor(*color)

            rect = QRect(option.rect)
            # Position on the right
            rect.setLeft(option.rect.right() - 14)  
            # Set width of the color box
            rect.setWidth(10)

            painter.fillRect(rect, QBrush(brush_color))




########################################################################
#
#   DISABLED WHILE THREADING IS NOT WORKING
#
# vvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvv


#   Generates Thumbnails in Threads
# class ThumbnailThread(QThread):
#     thumbnail_ready = Signal(QImage, int, int)

#     def __init__(self, filepath, width, height, channel, allowThumb, funct_getImage):
#         super().__init__()
#         self.filepath = filepath
#         self.width = width
#         self.height = height
#         self.channel = channel
#         self.allowThumb = allowThumb
#         self.getThumbImage = funct_getImage


#     def thread_log(self, msg):
#         import os
#         from datetime import datetime

#         log_path = r"c:\Users\Joshua Breckeen\Desktop\LOG-FU.txt"


#         with open(log_path, "a", encoding="utf-8") as f:
#             f.write(f"{datetime.now()} | {msg}\n")
#             f.flush()
#             os.fsync(f.fileno())  # force write to disk


#     def run(self):
#         try:
#             img = self.getThumbImage(self.filepath, self.width, self.height, self.channel, self.allowThumb)

#             if img is None or img.isNull():
#                 return None

#             #   Maintain aspect ratio: Calculate new height
#             aspectRatio = img.height() / img.width()
#             new_height = int(self.width * aspectRatio)

#             #   Scale the QImage to fill the QLabel's width while maintaining aspect ratio
#             scaledImg = img.scaled(self.width, new_height, Qt.KeepAspectRatio, Qt.SmoothTransformation)

#             #   Emit signal to update the UI with the pixmap
#             self.thumbnail_ready.emit(scaledImg, new_height, self.width)

#         except:
#             return None

#   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
#########################################################################




#	Popup for update message
class UpdateDialog(QDialog):
    '''Display import update messages in a two-column table.'''

    def __init__(self, updateMsgList: bool, parent: Any=None):
        super().__init__(parent)
        self.setWindowTitle("Update Information")

        layout = QVBoxLayout()

        #	Add the "Updates" header at the top
        header_label = QLabel("Updates:")
        header_font = QFont()
        header_font.setBold(True)
        header_label.setFont(header_font)
        layout.addWidget(header_label)

        #	Create the table
        self.table = QTableWidget()
        self.table.setRowCount(len(updateMsgList))
        self.table.setColumnCount(2)

        #	Hide table lines and numbers
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setVisible(False)
        self.table.setShowGrid(False)

        #	Reduce the space between cells
        self.table.setContentsMargins(0, 0, 0, 0)
        self.table.setStyleSheet("QTableWidget::item { padding: 0px; }")

        #	Get the width of the longest text in the first column
        font_metrics = QFontMetrics(self.font())
        maxWidth_firstCol = 0
        maxWidth_secondCol = 0

        for rowData in updateMsgList:
            #	First column
            textFirst = str(rowData[0])
            textWidth_first = font_metrics.horizontalAdvance(textFirst)
            if textWidth_first > maxWidth_firstCol:
                maxWidth_firstCol = textWidth_first

            #	Second column
            textSecond = str(rowData[1])
            textWidth_second = font_metrics.horizontalAdvance(textSecond)
            if textWidth_second > maxWidth_secondCol:
                maxWidth_secondCol = textWidth_second

        #	Add margin for both columns
        firstColumn_width = maxWidth_firstCol + 20
        secondColumn_width = maxWidth_secondCol + 20

        #	Populate the table with data
        for rowIndex, rowData in enumerate(updateMsgList):
            for colIndex, cellData in enumerate(rowData):
                item = QTableWidgetItem(str(cellData))
                item.setFlags(Qt.NoItemFlags)
                self.table.setItem(rowIndex, colIndex, item)

        #	Set column widths
        self.table.setColumnWidth(0, firstColumn_width)
        self.table.setColumnWidth(1, secondColumn_width)

        #	Last column stretches
        self.table.horizontalHeader().setStretchLastSection(False)

        #	Add the table
        layout.addWidget(self.table)

        # Add a close button
        b_close = QPushButton("Close")
        b_close.clicked.connect(self.close)
        layout.addWidget(b_close)

        # Set the dialog layout
        self.setLayout(layout)

        # Adjust the window width to match the table content
        totalTable_width = firstColumn_width + secondColumn_width + 50
        self.resize(totalTable_width, self.table.verticalHeader().length() + 100)
