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


from typing import TYPE_CHECKING

from Prism_Fusion_Variables import Prism_Fusion_Variables
from Prism_Fusion_externalAccess_Functions import Prism_Fusion_externalAccess_Functions
from Prism_Fusion_Functions import Prism_Fusion_Functions
from Prism_Fusion_Integration import Prism_Fusion_Integration


if TYPE_CHECKING:
    from PrismCore import PrismCore


class Prism_Plugin_Fusion(
    Prism_Fusion_Variables,
    Prism_Fusion_externalAccess_Functions,
    Prism_Fusion_Functions,
    Prism_Fusion_Integration,
):
    '''Combine Fusion's runtime callbacks, settings, and integration installer.

    Args:
    ------
    - core (PrismCore): The Prism core that owns this plugin.
    '''

    def __init__(self, core: 'PrismCore'):
        Prism_Fusion_Variables.__init__(self, core, self)
        Prism_Fusion_externalAccess_Functions.__init__(self, core, self)
        Prism_Fusion_Functions.__init__(self, core, self)
        Prism_Fusion_Integration.__init__(self, core, self)
