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
import platform
import shutil
from typing import Any, TYPE_CHECKING

from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from PrismUtils.Decorators import err_catcher_plugin as err_catcher

if TYPE_CHECKING:
	from PrismCore import PrismCore

from Prism_Fusion_Logger import getLogger
logger = getLogger("INSTALLATION")


class Prism_Fusion_Integration(object):
	'''Install and remove Fusion's Prism menu, startup scripts, and utilities.

	Args:
	------
	- core (PrismCore): The Prism core that manages the integration.
	- plugin: The Fusion plugin instance.

	API:
	------
	- addIntegration(): Install the Fusion integration in a user preferences folder.
	- removeIntegration(): Remove the installed integration files.
	'''

	def __init__(self, core: 'PrismCore', plugin: Any):
		self.core = core
		self.plugin = plugin

		self.scripts = [
				"Prism_Menu.py",
				"LoaderFromSaver.lua",
				"Fusion.ico",
				"Prism_Fusion_Bridge.py",
				"Prism_Fusion_Host.py",
				"startupDialog.py",
				"FocusActiveTool.py",
			]

		self.devscripts = [
				"pdmExecuteCode.py",
				"sandbox1.py",
		]
		self.configs = [
			"PrismMenu.fu",
			# "PrismEvents.fu",
		]
		self.devconfigs = [
			"PrismDevMenu.fu",
		]
		
		if platform.system() == "Windows":
			self.examplePath = os.path.join(
				os.environ["appdata"], "Blackmagic Design", "Fusion"
			)

		elif platform.system() == "Linux":
			userName = (
				os.environ["SUDO_USER"]
				if "SUDO_USER" in os.environ
				else os.environ["USER"]
			)
			self.examplePath = "/home/%s/.fusion/BlackmagicDesign/Fusion" % userName

		elif platform.system() == "Darwin":
			userName = (
				os.environ["SUDO_USER"]
				if "SUDO_USER" in os.environ
				else os.environ["USER"]
			)
			self.examplePath = (
				"/Users/%s/Library/Application Support/Blackmagic Design/Fusion"
				% userName
			)


	@err_catcher(name=__name__)
	def getExecutable(self) -> Any:
		'''Get the default Fusion executable path for the current platform.

		Returns:
			str: The Windows default path, or an empty string on other platforms.
		'''

		execPath = ""
		if platform.system() == "Windows":
			execPath = "C:\\Program Files\\Blackmagic Design\\Fusion 9\\Fusion.exe"

		return execPath
	

	@err_catcher(name=__name__)
	def addIntegration(self, installPath: str) -> bool:
		'''Install the menu and scripts while preserving the existing startup mode.

		Args:
			installPath (str): Fusion preferences directory containing Scripts.

		Returns:
			bool: True on success; False if installation fails.
		'''

		logger.debug("Installing Fusion integration", path=installPath)

		scripts = self.scripts.copy()
		configs = self.configs.copy()

		# Check if we are installing devtools.
		if self.core.ps:
			userSettingDialog = self.core.ps.findChild(QWidget, "dlg_UserSettings")
			if userSettingDialog:
				if hasattr(userSettingDialog, 'chk_installDevTools'):
					chk_installDevTools = getattr(userSettingDialog, 'chk_installDevTools')
					# self.core.popup(str(gb_bldInstallDevTools.isChecked()))
					if chk_installDevTools.isChecked():
						scripts.extend(self.devscripts)
						configs.extend(self.devconfigs)
		try:
			if not os.path.exists(installPath):
				QMessageBox.warning(
					self.core.messageParent,
					"Prism Integration",
					"Invalid Fusion path: %s.\nThe path doesn't exist." % installPath,
					QMessageBox.Ok,
				)
				return False

			integrationBase = os.path.join(
				os.path.dirname(os.path.dirname(__file__)), "Integration"
			)
			addedFiles = []

			# "PrismMenu.fu" add a Prism menu, but leads to freezes
			for i in configs:
				origFile = os.path.join(integrationBase, i)
				targetFile = os.path.join(installPath, "Config", i)

				if not os.path.exists(os.path.dirname(targetFile)):
					os.makedirs(os.path.dirname(targetFile))
					addedFiles.append(os.path.dirname(targetFile))

				if os.path.exists(targetFile):
					os.remove(targetFile)

				shutil.copy2(origFile, targetFile)
				addedFiles.append(targetFile)

			# .scriptlib Files
			for i in ["PrismInit.scriptlib", "PrismAutostart.config"]:
				origFile = os.path.join(integrationBase, i)
				targetFile = os.path.join(installPath, "Scripts", i)

				if i == "PrismAutostart.config" and os.path.isfile(targetFile):
					continue

				if not os.path.exists(os.path.dirname(targetFile)):
					os.makedirs(os.path.dirname(targetFile))
					addedFiles.append(os.path.dirname(targetFile))

				if os.path.exists(targetFile):
					os.remove(targetFile)

				shutil.copy2(origFile, targetFile)
				addedFiles.append(targetFile)

			for i in scripts:
				origFile = os.path.join(integrationBase, i)
				targetFile = os.path.join(installPath, "Scripts", "Prism", i)

				if not os.path.exists(os.path.dirname(targetFile)):
					os.makedirs(os.path.dirname(targetFile))
					addedFiles.append(os.path.dirname(targetFile))

				if os.path.exists(targetFile):
					os.remove(targetFile)

				shutil.copy2(origFile, targetFile)
				addedFiles.append(targetFile)

				if i == "Prism_Fusion_Bridge.py":
					with open(targetFile, "r") as init:
						initStr = init.read()

					with open(targetFile, "w") as init:
						initStr = initStr.replace(
							"@PRISM_ROOT@", self.core.prismRoot.replace("\\", "/")
						)
						initStr = initStr.replace(
							"@PLUGIN_ROOT@", os.path.dirname(os.path.dirname(__file__)).replace("\\", "/")
						)
						init.write(initStr)

			if platform.system() in ["Linux", "Darwin"]:
				for i in addedFiles:
					os.chmod(i, 0o777)

			logger.debug("Installed Fusion integration", path=installPath)
			return True

		except Exception as e:
			logger.exception("Failed to install Fusion integration", path=installPath)
			exc_type, exc_obj, exc_tb = sys.exc_info()

			msgStr = (
				"Errors occurred during the installation of the Fusion integration.\nThe installation is possibly incomplete.\n\n%s\n%s\n%s"
				% (str(e), exc_type, exc_tb.tb_lineno)
			)
			msgStr += "\n\nRunning this application as administrator could solve this problem eventually."

			QMessageBox.warning(self.core.messageParent,
								"Prism Integration", msgStr)
			return False

	@err_catcher(name=__name__)
	def removeIntegration(self, installPath: str) -> bool:
		'''Remove installed Fusion integration and legacy script files.

		Args:
			installPath (str): Fusion preferences directory containing Scripts.

		Returns:
			bool: True on success; False if removal fails.
		'''

		try:
			pFiles = []
			for i in self.configs:
				pFiles.append(
					os.path.join(installPath, "Config", i)
				)
			for i in self.devconfigs:
				pFiles.append(
					os.path.join(installPath, "Config", i)
				)
			
			pFiles.append(os.path.join(installPath, "Scripts", "PrismInit.scriptlib"))
			pFiles.append(os.path.join(installPath, "Scripts", "PrismAutostart.config"))

			for file in self.devscripts:
				pFiles.append(
					os.path.join(
						installPath, "Scripts", "Prism", file
					)
				)

			for i in pFiles:
				if os.path.exists(i):
					os.remove(i)

			pfolder = os.path.join(installPath, "Scripts", "Prism")
			if not os.listdir(pfolder):
				os.rmdir(pfolder)

			return True

		except Exception as e:
			exc_type, exc_obj, exc_tb = sys.exc_info()

			msgStr = (
				"Errors occurred during the removal of the Fusion integration.\n\n%s\n%s\n%s"
				% (str(e), exc_type, exc_tb.tb_lineno)
			)
			msgStr += "\n\nRunning this application as administrator could solve this problem eventually."

			QMessageBox.warning(self.core.messageParent,
								"Prism Integration", msgStr)
			return False

	@err_catcher(name=__name__)
	def updateInstallerUI(self, userFolders: bool, pItem: Any) -> bool:
		'''Add the Fusion integration and its default path to Prism's installer.

		Args:
			userFolders: User folders passed by Prism's installer.
			pItem: The installer tree item that receives the Fusion entry.
		'''
		try:
			pluginItem = QTreeWidgetItem([self.plugin.pluginName])
			pItem.addChild(pluginItem)

			pluginPath = self.examplePath

			if pluginPath != None and os.path.exists(pluginPath):
				pluginItem.setCheckState(0, Qt.Checked)
				pluginItem.setText(1, pluginPath)
				pluginItem.setToolTip(0, pluginPath)
			else:
				pluginItem.setCheckState(0, Qt.Unchecked)
				pluginItem.setText(1, "< doubleclick to browse path >")

		except Exception as e:
			exc_type, exc_obj, exc_tb = sys.exc_info()
			msg = QMessageBox.warning(
				self.core.messageParent,
				"Prism Installation",
				"Errors occurred during the installation.\n The installation is possibly incomplete.\n\n%s\n%s\n%s\n%s"
				% (__file__, str(e), exc_type, exc_tb.tb_lineno),
			)
			return False

	@err_catcher(name=__name__)
	def installerExecute(self, fusionItem: Any, result: Any) -> Any:
		'''Install Fusion when its entry is checked in Prism's installer.

		Args:
			fusionItem: The Fusion installer tree item and selected path.
			result (dict): Installation results updated with the Fusion outcome.

		Returns:
			list or bool: Installed paths, or False if an error occurs.
		'''

		try:
			installLocs = []

			if fusionItem.checkState(0) == Qt.Checked and os.path.exists(
				fusionItem.text(1)
			):
				result["Fusion integration"] = self.core.integration.addIntegration(
					self.plugin.pluginName, path=fusionItem.text(1), quiet=True)
				if result["Fusion integration"]:
					installLocs.append(fusionItem.text(1))

			return installLocs
		
		except Exception as e:
			exc_type, exc_obj, exc_tb = sys.exc_info()
			msg = QMessageBox.warning(
				self.core.messageParent,
				"Prism Installation",
				"Errors occurred during the installation.\n The installation is possibly incomplete.\n\n%s\n%s\n%s\n%s"
				% (__file__, str(e), exc_type, exc_tb.tb_lineno),
			)
			return False
