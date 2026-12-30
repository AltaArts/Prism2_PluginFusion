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
else:
    Tool_ = Any
    Composition_ = Any
    FlowView_ = Any


from Prism_Fusion_Logger import getLogger
logger = getLogger("OBJECT 3D IMPORT")


scriptDir = os.path.dirname(os.path.dirname(__file__))
STATE_ICON = os.path.join(scriptDir, "Icons", "Geo.png")


class Object3d_ImportClass(object):
    '''Manage 3D object imports and their associated Fusion tools.

    API:
        setup initializes the state; importObject imports or updates the asset.
        getStateProps provides the data saved by the State Manager.
    '''

    className = "Object3d_Import"
    listType = "Import"
    stateCategories = {"Import3d": [{"label": className, "stateType": className}]}

    @err_catcher(name=__name__)
    def setup(
        self,
        state: Any,
        core: 'PrismCore',
        stateManager: 'StateManager',
        node: Any=None,
        importPath: Optional[str]=None,
        stateData: Optional[dict[str, Any]]=None,
        openProductsBrowser: bool=True,
        settings: Optional[dict[str, Any]]=None,
    ) -> Optional[bool]:
        '''Initialize the 3D object import state and restore or import an asset.

        Args:
            state: State Manager tree item.
            core: Prism core instance.
            stateManager: Owning State Manager.
            node: Optional Fusion node supplied by Prism.
            importPath (str): Optional asset path to import.
            stateData (dict): Previously saved state settings, if present.
            openProductsBrowser (bool): Allow selecting an asset during setup.
            settings (dict): Optional settings supplied for the import.

        Returns:
            bool or None: False if initialization is cancelled or fails; otherwise None.
        '''
        logger.debug("Initializing 3D object import", path=importPath, restored=stateData is not None)
        
        self.state = state
        self.stateMode = "Object3d_Import"                           #   TODO  Handle setting stateMode for the UI label.

        self.core = core
        self.stateManager = stateManager
        self.fuseFuncts = self.core.appPlugin

        self.supportedFormats = [".fbx", ".abc"]

        self.taskName = ""
        self.setName = ""

        stateNameTemplate = "{entity}_{product}_{version}"
        self.stateNameTemplate = self.core.getConfig(
            "globals",
            "defaultImportStateName",
            configPath=self.core.prismIni,
        ) or stateNameTemplate
        self.e_name.setText(self.stateNameTemplate)
        self.l_name.setVisible(False)
        self.e_name.setVisible(False)

        self.oldPalette = self.b_importLatest.palette()
        self.updatePalette = QPalette()
        self.updatePalette.setColor(QPalette.Button, QColor(200, 100, 0))
        self.updatePalette.setColor(QPalette.ButtonText, QColor(255, 255, 255))

        self.cb_taskColor.setFixedWidth(125)
        #	Gets task color settings from the DCC settings
        self.taskColorMode = self.core.getConfig("Fusion", "taskColorMode")
        if self.taskColorMode == "Disabled":
            self.cb_taskColor.hide()
        else:
            self.cb_taskColor.show()
            self.populateTaskColorCombo()

        createEmptyState = (
            QApplication.keyboardModifiers() == Qt.ControlModifier
            or not self.core.uiAvailable
        ) or not openProductsBrowser

        if (
            importPath is None
            and stateData is None
            and not createEmptyState
            and not self.stateManager.standalone
        ):
            importPaths = self.requestImportPaths()
            if importPaths:
                importPath = importPaths[-1]
                if len(importPaths) > 1:
                    for importPath in importPaths[:-1]:
                        stateManager.importFile(importPath)

        if importPath:
            _, extension = os.path.splitext(importPath)

            if extension.lower() not in self.supportedFormats:
                self.core.popup(f"{extension.upper()} is not supported with this Import State")
                return False
            
            self.setImportPath(importPath)
            result = self.importObject(settings=settings)

            if not result:
                return False
        elif (
            stateData is None
            and not createEmptyState
            and not self.stateManager.standalone
        ):
            return False

        getattr(self.core.appPlugin, "sm_import_startup", lambda x: None)(self)                 #   USED???

        self.connectEvents()

        if stateData is not None:
            self.loadData(stateData)

        tip = ("Create a simple Fusion 3d scene.\n\n"
               "This will add and connect:\n"
               "A Merge3d and a Renderer3d")
        self.b_create3dScene.setToolTip(tip)

        self.nameChanged()
        self.updateUi()


    @err_catcher(name=__name__)
    def setStateMode(self, stateMode: str):
        '''Set the state mode and update its UI label.

        Args:
            stateMode (str): Mode to display and save with the state.
        '''

        self.stateMode = stateMode
        self.l_class.setText(stateMode)


    @err_catcher(name=__name__)
    def requestImportPaths(self) -> Any:
        '''Open the Product Browser and return its selected path in a list.

        Returns:
            list: The path selected in the Product Browser.
        '''

        #   Calls the Prism Library window as per Prism settings from callback in Librries plugin

        # DISABLED - So will always open ProjectBrowser->Products tab
        #   vvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvvv
        # # result = self.core.callback("requestImportPath", self.stateManager)     #   TODO This causes issue on one machine when opening SM after import
        # result = self.core.callback("requestImportPath", self)     #   TODO This works but window behind SM.

        # #   If user selects from Library, returns file path
        # for res in result:
        #     if isinstance(res, dict) and res.get("importPaths") is not None:
        #         return res["importPaths"]

        #   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

        #   Calls Product Browser
        with self.core.waitPopup(self.core, "Opening Product Browser..."):
            import ProductBrowser
            ts = ProductBrowser.ProductBrowser(core=self.core, importState=self)
            self.core.parentWindow(ts)
        ts.exec_()
        #   If user selects from Library, returns file path
        importPath = [ts.productPath]
        return importPath


    @err_catcher(name=__name__)
    def loadData(self, data: Any):
        '''Restore saved state settings and notify Prism that they were loaded.

        Args:
            data (dict): Saved state properties.
        '''

        if "statename" in data:
            self.e_name.setText(data["statename"])
        if "stateUID" in data:
            self.stateUID = data["stateUID"]
        if "statemode" in data:
            self.setStateMode(data["statemode"])
        if "taskColor" in data:
            idx = self.cb_taskColor.findText(data["taskColor"])
            if idx != -1:
                self.cb_taskColor.setCurrentIndex(idx)
        if "object3dFilepath" in data:
            data["object3dFilepath"] = getattr(
                self.core.appPlugin, "sm_import_fixImportPath", lambda x: x
            )(data["object3dFilepath"])
            self.setImportPath(data["object3dFilepath"])
        if "taskname" in data:
            self.taskName = data["taskname"]
        if "setname" in data:
            self.setName = data["setname"]
        if "autoUpdate" in data:
            self.chb_autoUpdate.setChecked(eval(data["autoUpdate"]))

        self.core.callback("onStateSettingsLoaded", self, data)


    @err_catcher(name=__name__)
    def connectEvents(self):
        '''Connect the state controls to their handlers and save callbacks.'''

        self.e_name.textChanged.connect(self.nameChanged)
        self.e_name.editingFinished.connect(self.stateManager.saveStatesToScene)
        #   This is the "Browse" button
        self.b_browse.clicked.connect(self.browse)
        self.b_browse.customContextMenuRequested.connect(self.openFolder)
        #   This is the "Re-Import" button
        self.b_import.clicked.connect(lambda: self.importObject(update=True))
        self.b_importLatest.clicked.connect(self.importLatest)
        self.chb_autoUpdate.stateChanged.connect(self.autoUpdateChanged)
        self.b_create3dScene.clicked.connect(self.create3dScene)
        self.b_focusView.clicked.connect(self.focusView)
        self.cb_taskColor.currentIndexChanged.connect(lambda: self.setToolColor(self.cb_taskColor.currentText()))


    @err_catcher(name=__name__)
    def populateTaskColorCombo(self):
        '''Populate the task color selector with Fusion's configured colors.'''

        #   Clear existing items
        self.cb_taskColor.clear()

        # Loop through color dictionary and add items with icons
        for key in self.fuseFuncts.fusionToolsColorsDict.keys():
            name = key
            color = self.fuseFuncts.fusionToolsColorsDict[key]

            # Create a QColor from the RGB values
            qcolor = QColor.fromRgbF(color['R'], color['G'], color['B'])

            # Create icon with the color
            icon = self.fuseFuncts.create_color_icon(qcolor)
            self.cb_taskColor.addItem(QIcon(icon), name)


    @err_catcher(name=__name__)
    def nameChanged(self, text: Optional[str]=None):
        '''Resolve the state name template and save the updated state.

        Args:
            text (str): Text supplied by the UI signal; the editor is read directly.
        '''

        text = self.e_name.text()
        cacheData = self.core.paths.getCachePathData(self.getImportPath())
        if cacheData.get("type") == "asset":
            cacheData["entity"] = os.path.basename(cacheData.get("asset_path", ""))
        elif cacheData.get("type") == "shot":
            shotName = self.core.entities.getShotName(cacheData)
            if shotName:
                cacheData["entity"] = shotName

        num = 0

        try:
            if "{#}" in text:
                while True:
                    cacheData["#"] = num or ""
                    name = text.format(**cacheData)
                    for state in self.stateManager.states:
                        if state.ui.listType != "Import":
                            continue

                        if state is self.state:
                            continue

                        if state.text(0) == name:
                            num += 1
                            break
                    else:
                        break
            else:
                name = text.format(**cacheData)

        except Exception as e:
            name = text

        #   Set the name for the State list
        self.state.setText(0, name)
        #   Add icon to State name
        self.state.setIcon(0, QIcon(STATE_ICON))

        self.stateManager.saveImports()
        self.stateManager.saveStatesToScene()


    @err_catcher(name=__name__)
    def getSortKey(self) -> Any:
        '''Return the product name from the current import path, if available.'''

        cacheData = self.core.paths.getCachePathData(self.getImportPath())
        return cacheData.get("product")


    @err_catcher(name=__name__)
    def browse(self):
        '''Choose a product and update the import when a path is selected.'''

        with self.core.waitPopup(self.core, "Opening Product Browser..."):
            import ProductBrowser
            ts = ProductBrowser.ProductBrowser(core=self.core, importState=self)
            self.core.parentWindow(ts)

            ####	This is cover a small bug in Prism 2.1.5 -- Maybe can be removed in future versions
            self.fuseFuncts.selectInProductBrowser(ts, self.getImportPath())

        ts.exec_()
        importPath = ts.productPath

        if importPath:
            result = self.importObject(update=True, path=importPath)
            if result:
                self.setImportPath(importPath)
            self.updateUi()


    @err_catcher(name=__name__)
    def openFolder(self, pos: Any):
        '''Open the current import's folder from the browse button menu.

        Args:
            pos: Context-menu position supplied by the UI signal.
        '''

        path = self.getImportPath()
        if os.path.isfile(path):
            path = os.path.dirname(path)

        self.core.openFolder(path)


    @err_catcher(name=__name__)
    def getImportPath(self) -> Any:
        '''Return the normalized import path, or an empty string if unset.'''

        path = getattr(self, "importPath", "")
        if path:
            path = os.path.normpath(path)

        return path


    @err_catcher(name=__name__)
    def setImportPath(self, path: str):
        '''Store the import path and update the state UI and saved data.

        Args:
            path (str): Path to the imported product file.
        '''

        self.importPath = path
        self.w_currentVersion.setToolTip(path)
        self.stateManager.saveImports()
        self.updateUi()
        self.stateManager.saveStatesToScene()


    @err_catcher(name=__name__)
    def isShotCam(self, path: Optional[str]=None) -> bool:
        '''Check whether a path identifies an Alembic shot camera.

        Args:
            path (str): Path to check; defaults to the current import path.

        Returns:
            bool: True if the path matches the shot camera convention.
        '''

        if not path:
            path = self.getImportPath()
        return path.endswith(".abc") and "/_ShotCam/" in path


    @err_catcher(name=__name__)
    def autoUpdateChanged(self, checked: bool):
        '''Update version controls and import the latest version when enabled.

        Args:
            checked (bool): Whether automatic updates are enabled.
        '''

        self.w_latestVersion.setVisible(not checked)
        self.w_importLatest.setVisible(not checked)

        if checked:
            curVersion, latestVersion = self.checkLatestVersion()
            if self.chb_autoUpdate.isChecked():
                if curVersion.get("version") and latestVersion.get("version") and curVersion["version"] != latestVersion["version"]:
                    self.importLatest()

        self.stateManager.saveImports()
        self.stateManager.saveStatesToScene()


    @err_catcher(name=__name__)
    def runSanityChecks(self, cachePath: str) -> bool:
        '''Run the checks enabled by the application plugin before import.

        Args:
            cachePath (str): Path to the product file being imported.

        Returns:
            bool: False if a check rejects the import; otherwise True.
        '''

        result = True

        if getattr(self.core.appPlugin, "hasFrameRange", True):
            result = self.checkFrameRange(cachePath)

        if not result:
            return False

        return True


    @err_catcher(name=__name__)
    def checkFrameRange(self, cachePath: str) -> bool:
        '''Ask whether to continue when the import and scene FPS differ.

        Args:
            cachePath (str): Path used to locate the import's version info.

        Returns:
            bool: False if the user cancels; otherwise True.
        '''

        versionInfoPath = self.core.getVersioninfoPath(
            self.core.products.getVersionInfoPathFromProductFilepath(cachePath)
        )

        impFPS = self.core.getConfig("fps", configPath=versionInfoPath)
        curFPS = self.core.getFPS()
        if not impFPS or not curFPS or impFPS == curFPS:
            return True

        fString = (
            "The FPS of the import doesn't match the FPS of the current scene:\n\nCurrent scene FPS:\t%s\nImport FPS:\t\t%s"
            % (curFPS, impFPS)
        )

        result = self.core.popupQuestion(
            fString,
            title="FPS mismatch",
            buttons=["Continue", "Cancel"],
            icon=QMessageBox.Warning,
        )

        if result == "Cancel":
            return False

        return True


    @err_catcher(name=__name__)
    def importObject(self, update: bool=False, path: Optional[str]=None, settings: Optional[dict[str, Any]]=None) -> Any:
        '''Import or update the object and save the resulting state.

        Args:
            update (bool): Update the existing import rather than create a UID.
            path (str): Product file to import; defaults to the saved path.
            settings (dict): Optional settings supplied by Prism.

        Returns:
            The import result, or None if the import is cancelled or cannot proceed.
        '''

        logger.debug("Importing 3D object", path=path, update=update)

        if not update:
            self.stateUID = Helper.createUUID()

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

        cacheData = self.core.paths.getCachePathData(impFileName)

        self.taskName = cacheData.get("task")
        doImport = True

        
		#	Set node name
        productName = cacheData["product"]
        productVersion = cacheData["version"]
        toolName = f"{productName}_{productVersion}"

        #   Get file extension
        _, extension = os.path.splitext(impFileName)

        #   Make node data
        toolData = {"toolName": toolName,
                    "toolUID": self.stateUID,
                    "stateUID": self.stateUID,
                    "version": productVersion,
                    "object3dFilepath": impFileName,
                    "product": productName,
                    "listType": "import3d",
                    "format": extension.lower(),
                    "toolColor": self.cb_taskColor.currentText()}
        
        #   Call import function
        importResult = self.fuseFuncts.import3dObject(self,
                                                      UUID=self.stateUID,
                                                      toolData=toolData,
                                                      update=update)

        if not importResult:
            result = None
            doImport = False
        else:
            result = importResult["result"]
            doImport = importResult["doImport"]
            if result and "mode" in importResult:
                self.setStateMode(importResult["mode"])

        if doImport:
            if result == "canceled":
                return

            if not result:
                msgStr = "Import failed: %s" % impFileName
                self.core.popup(msgStr, title="ImportFile")

        kwargs = {
            "state": self,
            "scenefile": fileName,
            "importfile": impFileName,
        }
        self.core.callback("postImport", **kwargs)
        self.setImportPath(impFileName)
        self.stateManager.saveImports()
        self.updateUi()
        self.stateManager.saveStatesToScene()

        return result


    @err_catcher(name=__name__)
    def importLatest(self, refreshUi: bool=True, selectedStates: bool=True):
        '''Import the latest product version, optionally for selected states.

        Args:
            refreshUi (bool): Refresh this state's UI before importing.
            selectedStates (bool): Apply the update to other selected states.
        '''

        if refreshUi:
            self.updateUi()

        latestVersion = self.core.products.getLatestVersionFromPath(
            self.getImportPath()
        )
        filepath = self.core.products.getPreferredFileFromVersion(latestVersion)
        if not filepath:
            if not self.chb_autoUpdate.isChecked():
                self.core.popup("Couldn't get latest version.")
            return

        prevState = self.stateManager.applyChangesToSelection
        self.stateManager.applyChangesToSelection = False
        self.setImportPath(filepath)
        self.importObject(update=True)
        if selectedStates:
            selStates = self.stateManager.getSelectedStates()
            for state in selStates:
                if state.__hash__() == self.state.__hash__():
                    continue

                if hasattr(state.ui, "importLatest"):
                    state.ui.importLatest(refreshUi=refreshUi, selectedStates=False)

        self.stateManager.applyChangesToSelection = prevState


    @err_catcher(name=__name__)
    def checkLatestVersion(self) -> tuple[Any, ...]:
        '''Get the current and latest version information for the import.

        Returns:
            tuple: Current and latest version dictionaries; the latter is empty
                when no latest version is found.
        '''

        path = self.getImportPath()
        curVersionName = self.core.products.getVersionFromFilepath(path) or ""
        curVersionData = {"version": curVersionName, "path": path}
        latestVersion = self.core.products.getLatestVersionFromPath(path)
        if latestVersion:
            latestVersionData = {"version": latestVersion["version"], "path": latestVersion["path"]}
        else:
            latestVersionData = {}

        return curVersionData, latestVersionData


    @err_catcher(name=__name__)
    def setToolColor(self, color: str):
        '''Apply a configured task color to the tools belonging to this state.

        Args:
            color (str): Name of a color in the Fusion tools color dictionary.
        '''

        comp = self.fuseFuncts.getCurrentComp()
        
        #   Get rgb color from dict
        colorRGB = self.fuseFuncts.fusionToolsColorsDict[color]

        #   Get State Tools:
        stateTools = Fus.getToolsFromStateUIDs(comp, self.stateUID)

        #   Color tools
        for tool in stateTools:
            self.fuseFuncts.colorTools(tool, colorRGB)

        self.stateManager.saveImports()
        self.stateManager.saveStatesToScene()


    #   Centers Flow View on Tool
    @err_catcher(name=__name__)
    def focusView(self):
        '''Focus the Fusion flow view on this state's tool.'''

        self.fuseFuncts.sm_view_FocusStateTool(self.stateUID)


    #   Creates simple 3d Scene with Merge3d and Renderer3d
    @err_catcher(name=__name__)
    def create3dScene(self):
        '''Create a basic 3D scene for the import outside standalone mode.'''

        if self.stateManager.standalone:
            return

        result = self.fuseFuncts.create3dScene(self, self.stateUID)


    @err_catcher(name=__name__)
    def setStateColor(self, status: str):
        '''Set the import state's status color and repaint the state tree.

        Args:
            status (str): Status name, such as "ok", "warning", or "error".
        '''

        if status == "ok":
            statusColor = QColor(0, 130, 0)
        elif status == "warning":
            statusColor = QColor(200, 100, 0)
        elif status == "error":
            statusColor = QColor(130, 0, 0)
        else:
            statusColor = QColor(0, 0, 0, 0)

        self.statusColor = statusColor
        self.stateManager.tw_import.repaint()


    @err_catcher(name=__name__)
    def updateUi(self):
        '''Refresh version labels, update controls, and the state status.'''

        versions = self.checkLatestVersion()
        if versions:
            curVersion, latestVersion = versions
        else:
            curVersion = latestVersion = ""

        if curVersion.get("version") == "master":
            filepath = self.getImportPath()
            curVersionName = self.core.products.getMasterVersionLabel(filepath)
        else:
            curVersionName = curVersion.get("version")

        if latestVersion.get("version") == "master":
            filepath = latestVersion["path"]
            latestVersionName = self.core.products.getMasterVersionLabel(filepath)
        else:
            latestVersionName = latestVersion.get("version")

        self.l_curVersion.setText(curVersionName or "-")
        self.l_latestVersion.setText(latestVersionName or "-")

        status = "error"
        if self.chb_autoUpdate.isChecked():
            if curVersionName and latestVersionName and curVersionName != latestVersionName:
                self.importLatest(refreshUi=False)

            if latestVersionName:
                status = "ok"
        else:
            useSS = getattr(self.core.appPlugin, "colorButtonWithStyleSheet", False)
            if (
                curVersionName
                and latestVersionName
                and curVersionName != latestVersionName
                and not curVersionName.startswith("master")
            ):
                status = "warning"
                if useSS:
                    self.b_importLatest.setStyleSheet(
                        "QPushButton { background-color: rgb(200,100,0); }"
                    )
                else:
                    self.b_importLatest.setPalette(self.updatePalette)
            else:
                if curVersionName and latestVersionName:
                    status = "ok"

                #   Color green if is latest version
                if useSS:
                    self.b_importLatest.setStyleSheet(
                        "QPushButton { background-color: rgb(0,130,0); }"
                    )

                else:
                    self.b_importLatest.setPalette(self.oldPalette)

        self.nameChanged()
        self.setStateColor(status)
        getattr(self.core.appPlugin, "sm_import_updateUi", lambda x: None)(self)


    @err_catcher(name=__name__)
    def preDelete(self, item: Any=None):
        '''Offer to remove the associated Fusion tool before deleting the state.

        Args:
            item: State item supplied by the deletion callback, if any.
        '''
        
        comp = self.fuseFuncts.getCurrentComp()

        try:
            #   Defaults to Delete the Node
            delAction = "Yes"

            if not self.core.uiAvailable:
                logger.debug(f"Deleting node: {item}")

            else:
                toolUID = self.stateUID
                toolName = Fus.getToolNameByUID(comp, toolUID)

                #   If the Loader exists, show popup question
                if toolName:
                    message = f"Would you like to also remove the associated Loader3d: {toolName}?"
                    buttons = ["Yes", "No"]
                    buttonToBool = {"Yes": True, "No": False}

                    response = self.core.popupQuestion(message, buttons=buttons, icon=QMessageBox.NoIcon)
                    delAction = buttonToBool.get(response, False)

                    self.fuseFuncts.deleteNode(toolUID, delAction=delAction)
        except:
            logger.warning("ERROR: Unable to remove Loader3d from Comp")


    @err_catcher(name=__name__)
    def getStateProps(self) -> dict[str, Any]:
        '''Return the state properties saved by the State Manager.'''
        
        return {
            "statename": self.e_name.text(),
            "stateUID": self.stateUID,
            "statemode": self.stateMode,
            "taskColor": self.cb_taskColor.currentText(),
            "object3dFilepath": self.getImportPath(),
            "autoUpdate": str(self.chb_autoUpdate.isChecked()),
            "taskname": self.taskName,
            "setname": self.setName,
        }
