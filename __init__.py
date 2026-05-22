import bpy
import os

LRF_RES = (1280, 720)
MP4_RES = (3840, 2160)
SCALE_X = MP4_RES[0] / LRF_RES[0]
SCALE_Y = MP4_RES[1] / LRF_RES[1]

# ── Traductions ───────────────────────────────────────────────────────────────
# L'anglais est la langue de base (strings dans le code).
# On ajoute uniquement le français ici.

translations_dict = {
    "fr_FR": {
        # Panel
        ("*", "LRF 1280x720 <-> MP4 3840x2160"):
            "LRF 1280x720 <-> MP4 3840x2160",
        ("*", "Clips detected in sequencer:"):
            "Clips détectés dans le séquenceur :",
        ("*", "LRF (proxy):  {} clip(s)"):
            "LRF (proxy) :  {} clip(s)",
        ("*", "MP4 (4K):     {} clip(s)"):
            "MP4 (4K) :    {} clip(s)",
        ("*", "Selected only"):
            "Sélectionnés seulement",
        ("*", "Process only selected clips in the sequencer"):
            "Traite uniquement les clips sélectionnés dans le séquenceur",

        # Opérateurs — labels
        ("*", "LRF  ->  MP4 (high res)"):
            "LRF  ->  MP4 (haute rés.)",
        ("*", "MP4  ->  LRF (proxy)"):
            "MP4  ->  LRF (proxy)",
        ("*", "List LRF clips"):
            "Lister les clips LRF",

        # Opérateurs — descriptions
        ("*", "Replace all LRF clips with their high-resolution MP4 version"):
            "Remplace tous les clips LRF par leur version MP4 haute résolution",
        ("*", "Replace all MP4 clips with their low-resolution LRF proxy"):
            "Remplace tous les clips MP4 par leur proxy LRF basse résolution",
        ("*", "Print the list of detected LRF clips to the console"):
            "Affiche dans la console la liste des clips LRF détectés",

        # Messages report
        ("*", "No LRF clip found."):
            "Aucun clip LRF trouvé.",
        ("*", "No MP4 clip found."):
            "Aucun clip MP4 trouvé.",
        ("*", "{} clip(s) replaced: LRF -> MP4."):
            "{} clip(s) remplacé(s) : LRF -> MP4.",
        ("*", "{} clip(s) replaced: MP4 -> LRF."):
            "{} clip(s) remplacé(s) : MP4 -> LRF.",
        ("*", "No clip replaced."):
            "Aucun clip remplacé.",
        ("*", "{} LRF clip(s) detected - see console."):
            "{} clip(s) LRF détecté(s) - voir la console.",
    }
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def iface_(msg):
    """Traduit un message via le système i18n de Blender."""
    return bpy.app.translations.pgettext(msg)


def get_strips_by_ext(context, ext, selected_only):
    se = context.scene.sequence_editor
    if se is None:
        return []
    result = []
    for strip in se.strips_all:
        if strip.type != 'MOVIE':
            continue
        filepath = bpy.path.abspath(strip.filepath)
        if os.path.splitext(filepath)[1].upper() != ext.upper():
            continue
        if selected_only and not strip.select:
            continue
        result.append(strip)
    return result


def swap_strip(strip, target_exts, scale_factor_x, scale_factor_y):
    filepath = bpy.path.abspath(strip.filepath)
    base = os.path.splitext(filepath)[0]
    new_path = None
    for ext in target_exts:
        candidate = base + ext
        if os.path.exists(candidate):
            new_path = candidate
            break
    if new_path is None:
        return False, f"File not found: {base}{target_exts[0]}"
    strip.filepath = bpy.path.relpath(new_path)
    t = strip.transform
    t.scale_x = t.scale_x * scale_factor_x
    t.scale_y = t.scale_y * scale_factor_y
    return True, f"OK: {os.path.basename(new_path)}"


def count_strips(context, ext, selected_only):
    return len(get_strips_by_ext(context, ext, selected_only))


# ── Opérateurs ────────────────────────────────────────────────────────────────

class SEQUENCER_OT_replace_lrf_mp4(bpy.types.Operator):
    bl_idname = "sequencer.replace_lrf_mp4"
    bl_label = "LRF  ->  MP4 (high res)"
    bl_description = "Replace all LRF clips with their high-resolution MP4 version"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        props = context.scene.dji_lrf_props
        strips = get_strips_by_ext(context, '.LRF', props.selected_only)
        if not strips:
            self.report({'WARNING'}, iface_("No LRF clip found."))
            return {'CANCELLED'}
        success, errors = 0, []
        for strip in strips:
            ok, msg = swap_strip(strip, [".MP4", ".mp4"], 1.0 / SCALE_X, 1.0 / SCALE_Y)
            if ok:
                success += 1
            else:
                errors.append(msg)
        context.scene.frame_current = context.scene.frame_current
        for err in errors:
            self.report({'WARNING'}, err)
        if success:
            self.report({'INFO'}, iface_("{} clip(s) replaced: LRF -> MP4.").format(success))
        else:
            self.report({'ERROR'}, iface_("No clip replaced."))
        return {'FINISHED'}


class SEQUENCER_OT_replace_mp4_lrf(bpy.types.Operator):
    bl_idname = "sequencer.replace_mp4_lrf"
    bl_label = "MP4  ->  LRF (proxy)"
    bl_description = "Replace all MP4 clips with their low-resolution LRF proxy"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        props = context.scene.dji_lrf_props
        strips = get_strips_by_ext(context, '.MP4', props.selected_only)
        if not strips:
            self.report({'WARNING'}, iface_("No MP4 clip found."))
            return {'CANCELLED'}
        success, errors = 0, []
        for strip in strips:
            ok, msg = swap_strip(strip, [".LRF", ".lrf"], SCALE_X, SCALE_Y)
            if ok:
                success += 1
            else:
                errors.append(msg)
        context.scene.frame_current = context.scene.frame_current
        for err in errors:
            self.report({'WARNING'}, err)
        if success:
            self.report({'INFO'}, iface_("{} clip(s) replaced: MP4 -> LRF.").format(success))
        else:
            self.report({'ERROR'}, iface_("No clip replaced."))
        return {'FINISHED'}


class SEQUENCER_OT_preview_lrf(bpy.types.Operator):
    bl_idname = "sequencer.preview_lrf_list"
    bl_label = "List LRF clips"
    bl_description = "Print the list of detected LRF clips to the console"
    bl_options = {'REGISTER'}

    def execute(self, context):
        props = context.scene.dji_lrf_props
        strips = get_strips_by_ext(context, '.LRF', props.selected_only)
        if not strips:
            self.report({'WARNING'}, iface_("No LRF clip found."))
            return {'CANCELLED'}
        print("\n[DJI] LRF clips detected:")
        for s in strips:
            name = os.path.basename(bpy.path.abspath(s.filepath))
            print(f"  * {name}  (track {s.channel}, frame {s.frame_start})")
        self.report({'INFO'}, iface_("{} LRF clip(s) detected - see console.").format(len(strips)))
        return {'FINISHED'}


# ── PropertyGroup ─────────────────────────────────────────────────────────────

class DJILRFProperties(bpy.types.PropertyGroup):
    selected_only: bpy.props.BoolProperty(
        name="Selected only",
        description="Process only selected clips in the sequencer",
        default=False,
    )


# ── Panel ─────────────────────────────────────────────────────────────────────

class SEQUENCER_PT_dji_tools(bpy.types.Panel):
    bl_label = "DJI Tools"
    bl_idname = "SEQUENCER_PT_dji_tools"
    bl_space_type = 'SEQUENCE_EDITOR'
    bl_region_type = 'UI'
    bl_category = "DJI Tools"

    @classmethod
    def poll(cls, context):
        return context.scene.sequence_editor is not None

    def draw(self, context):
        layout = self.layout
        props = context.scene.dji_lrf_props
        selected_only = props.selected_only

        # Compteurs
        box = layout.box()
        col = box.column(align=True)
        col.label(text="LRF 1280x720 <-> MP4 3840x2160", icon='FILE_MOVIE')
        n_lrf = count_strips(context, '.LRF', selected_only)
        n_mp4 = count_strips(context, '.MP4', selected_only)
        col.label(text=iface_("LRF (proxy):  {} clip(s)").format(n_lrf))
        col.label(text=iface_("MP4 (4K):     {} clip(s)").format(n_mp4))

        layout.separator()

        # Toggle
        layout.prop(props, "selected_only")

        layout.separator()

        # Boutons
        col_main = layout.column(align=True)
        col_main.scale_y = 1.5
        col_main.operator("sequencer.replace_lrf_mp4", icon='TRIA_RIGHT')
        col_main.operator("sequencer.replace_mp4_lrf", icon='TRIA_LEFT')

        layout.separator()

        layout.operator("sequencer.preview_lrf_list", icon='CONSOLE')


# ── Registration ──────────────────────────────────────────────────────────────

classes = (
    DJILRFProperties,
    SEQUENCER_OT_replace_lrf_mp4,
    SEQUENCER_OT_replace_mp4_lrf,
    SEQUENCER_OT_preview_lrf,
    SEQUENCER_PT_dji_tools,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.dji_lrf_props = bpy.props.PointerProperty(type=DJILRFProperties)
    bpy.app.translations.register(__name__, translations_dict)


def unregister():
    bpy.app.translations.unregister(__name__)
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    del bpy.types.Scene.dji_lrf_props


if __name__ == "__main__":
    register()
