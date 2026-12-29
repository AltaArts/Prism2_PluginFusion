# **Installation**

<br/>

Copy the directory named "Fusion" to a directory of your choice, or a Prism2 plugin directory.

It is suggested to have the Fusion plugin with the other DCC plugins in: *{drive}\ProgramData\Prism2\plugins*

Prism's default plugin directories are: *{installation path}\Plugins\Apps* and *{installation Path}\Plugins\Custom*.

You can add the additional plugin search paths in Prism2 settings.  Go to Settings->Plugins and click the gear icon.  This opens a dialogue and you may add additional search paths at the bottom.

Once added, select the "Add existing plugin" (plus icon) and navigate to where you saved the Fusion folder.

![Adding Plugin](DocsImages/Adding_Plugin.png)

<br/>

![Plugin Folder](DocsImages/Plugin_Folder.png)


Afterwards, you can select the Plugin autoload as desired:

![Autoload](DocsImages/Autoload.png)

To add the integration, go to the "DCC Apps" -> "Fusion" tab.  Then click the "add" button and navigate to the folder containing Fusion's "Scripts" directory - this is usually at "../AppData/Roaming/Blackmagic Design/Fusion".  If there is more than one version of Fusion installed, it is advisable to set the executable in the "Override" box in the DCC settings.

![Add DCC apps](DocsImages/Add_DCC_Apps.png)

<br/>

## **Python**


Fusion needs a Python 3 installation that it supports to run its scripts. Prism and its Qt interface run in a separate process using the Python bundled with Prism; they no longer need to run in Fusion's Python environment.

To check if Fusion can find the Python installation you can open the Console and click the “Py3” button at the top. If you can enter print("test") and execute it without error, Python is installed correctly.

After updating the plugin, add the Fusion integration again in Prism's DCC Apps settings to install the updated Fusion scripts. An existing startup-mode setting is preserved.

Fusion menu commands communicate with the Prism process over a local socket. Composition operations use Fusion's native scripting bridge. If multiple Fusion instances are open and the native bridge connects to a different session, Prism refuses the connection rather than modifying the wrong composition.

The installed integration has three main Python components:

- `Prism_Menu.py` receives startup and menu actions from Fusion.
- `Prism_Fusion_Bridge.py` starts the host and sends it commands.
- `Prism_Fusion_Host.py` owns the Prism core, command listener, and Fusion connection.

In automatic startup mode, Prism starts when Fusion opens, including when a composition is already open. After updating the integration, restart Fusion so the new startup scripts take effect.

If Prism does not start, check the Fusion Console and `Log\Prism_Fusion_Log.log` in the Fusion plugin directory. Fusion-side scripts and the separate Prism host write to the same log. When the active log file gets too large, it is automatically rotated to `Prism_Fusion_Log_old.log`, replacing the previous backup. Output from optional developer code also appears there. The Fusion plugin directory must be writable.
The **Open Log** button in Prism's Fusion DCC settings opens the current log.

In prompt mode, Fusion displays a **Start Prism** dialog. Selecting **Cancel** or closing the dialog leaves Prism stopped until a menu action is used.
The Lua startup script and Loader From Saver utility also print diagnostics directly to the Fusion Console.

___
jump to:

[**Interface**](Interface.md)

[**Rendering**](Rendering.md)

[**Importing Images**](Importing_2d.md)

[**Importing 3D**](Importing_3d.md)
