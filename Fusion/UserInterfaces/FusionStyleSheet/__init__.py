import os
from typing import Any


def load_stylesheet() -> Any:
	sFile = os.path.dirname(__file__) + "/Fusion.qss"
	if not os.path.exists(sFile):
		return ""

	with open(sFile, "r") as f:
		stylesheet = f.read()

	stylesheet = stylesheet.replace("qss:", os.path.dirname(__file__).replace("\\", "/") + "/")
	return stylesheet
