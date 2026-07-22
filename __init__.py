import bpy
import os

translations_dict = {
    "fr_FR": {
        # Panel
        ("*", "Clips detected in sequencer:"):
            "Clips détectés dans le séquenceur :",
        ("*", "Proxy ({}):  {} clip(s)"):
            "Proxy ({}) :  {} clip(s)",
        ("*", "High-res ({}):  {} clip(s)"):
            "Haute rés. ({}) :  {} clip(s)",
        ("*", "Selected only"):
            "Sélectionnés seulement",
        ("*", "Process only selected clips in the sequencer"):
            "Traite uniquement les clips sélectionnés dans le séquenceur",

        # Opérateurs — labels
        ("*", "Proxy  ->  High res"):
            "Proxy  ->  Haute rés.",
        ("*", "High res  ->  Proxy"):
            "Haute rés.  ->  Proxy",
        ("*", "List proxy clips"):
            "Lister les clips proxy",

        # Opérateurs — descriptions
        ("*", "Replace all proxy clips with their high-resolution version (extensions configurable in add-on preferences)"):
            "Remplace tous les clips proxy par leur version haute résolution (extensions configurables dans les préférences de l'add-on)",
        ("*", "Replace all high-resolution clips with their low-resolution proxy version (extensions configurable in add-on preferences)"):
            "Remplace tous les clips haute résolution par leur version proxy basse résolution (extensions configurables dans les préférences de l'add-on)",
        ("*", "Print the list of detected proxy clips to the console"):
            "Affiche dans la console la liste des clips proxy détectés",

        # Messages report
        ("*", "No proxy clip found."):
            "Aucun clip proxy trouvé.",
        ("*", "No high-res clip found."):
            "Aucun clip haute résolution trouvé.",
        ("*", "{} clip(s) replaced: proxy -> high res."):
            "{} clip(s) remplacé(s) : proxy -> haute rés.",
        ("*", "{} clip(s) replaced: high res -> proxy."):
            "{} clip(s) remplacé(s) : haute rés. -> proxy.",
        ("*", "No clip replaced."):
            "Aucun clip remplacé.",
        ("*", "{} proxy clip(s) detected - see console."):
            "{} clip(s) proxy détecté(s) - voir la console.",

        # Préférences
        ("*", "Proxy extension (low-res)"):
            "Extension proxy (basse résolution)",
        ("*", "File extension used for the low-resolution proxy clips (e.g. DJI LRF)"):
            "Extension des fichiers proxy basse résolution (ex : LRF pour DJI)",
        ("*", "High-res extension"):
            "Extension haute résolution",
        ("*", "File extension used for the high-resolution master clips (e.g. MP4)"):
            "Extension des fichiers vidéo haute résolution (ex : MP4)",
    }
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def iface_(msg):
    """Traduit un message via le système i18n de Blender."""
    return bpy.app.translations.pgettext(msg)


def get_extensions(context):
    """Retourne (proxy_ext, highres_ext) depuis les préférences de l'addon.
    Repli sur les valeurs par défaut (.LRF / .MP4) si les préférences ne
    sont pas accessibles — ex: script lancé via l'éditeur de texte
    (__name__ == "__main__"), où l'addon n'est pas enregistré sous son
    vrai nom de module dans context.preferences.addons."""
    default_proxy, default_highres = ".LRF", ".MP4"
    try:
        prefs = context.preferences.addons[__name__].preferences
        proxy_ext = prefs.proxy_ext.strip() or default_proxy
        highres_ext = prefs.highres_ext.strip() or default_highres
    except (KeyError, AttributeError):
        proxy_ext, highres_ext = default_proxy, default_highres
    if not proxy_ext.startswith("."):
        proxy_ext = "." + proxy_ext
    if not highres_ext.startswith("."):
        highres_ext = "." + highres_ext
    return proxy_ext, highres_ext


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


def list_dir_cached(folder, dir_cache):
    """Retourne le listing de `folder`, mis en cache dans `dir_cache`
    (dict partagé entre plusieurs strips traités dans le même batch) pour
    éviter de relire le même dossier à chaque strip."""
    if folder not in dir_cache:
        try:
            dir_cache[folder] = os.listdir(folder)
        except FileNotFoundError:
            dir_cache[folder] = None
    return dir_cache[folder]


def find_sibling_ci(folder, base_name, target_ext, dir_cache=None):
    """Cherche dans `folder` un fichier `base_name.<target_ext>` en ignorant
    la casse à la fois du nom de base et de l'extension. Plus robuste que
    de tester une liste fixe de variantes de casse (.MP4 / .mp4), car les
    caméras DJI et certains systèmes de fichiers peuvent produire des
    casses inattendues (.Mp4, .LRF, etc.).

    Si `dir_cache` est fourni (dict), le listing du dossier est mis en
    cache dedans plutôt que relu à chaque appel — utile quand on traite
    plusieurs strips du même dossier en une seule opération."""
    if dir_cache is not None:
        entries = list_dir_cached(folder, dir_cache)
    else:
        try:
            entries = os.listdir(folder)
        except FileNotFoundError:
            entries = None
    if entries is None:
        return None
    target_ext_lower = target_ext.lower()
    base_name_lower = base_name.lower()
    for fname in entries:
        fbase, fext = os.path.splitext(fname)
        if fbase.lower() == base_name_lower and fext.lower() == target_ext_lower:
            return os.path.join(folder, fname)
    return None


def get_movie_resolution(filepath):
    """Lit la résolution native d'un fichier vidéo en le chargeant
    temporairement comme MovieClip (bpy.data.movieclips). C'est plus fiable
    que de lire strip.elements[0].orig_width/height juste après un swap,
    car le timing de rafraîchissement des métadonnées d'un strip du
    séquenceur n'est pas garanti immédiatement après un changement de
    filepath. Le MovieClip temporaire est supprimé aussitôt après lecture.

    Retourne (width, height), ou None si la lecture échoue."""
    try:
        clip = bpy.data.movieclips.load(filepath)
    except RuntimeError:
        return None
    try:
        width, height = clip.size[0], clip.size[1]
    finally:
        bpy.data.movieclips.remove(clip)
    if width <= 0 or height <= 0:
        return None
    return width, height


def get_movie_resolution_cached(filepath, res_cache=None):
    """Variante de get_movie_resolution avec cache partagé (par chemin de
    fichier absolu), pour éviter de recharger le même fichier plusieurs
    fois dans un même batch."""
    if res_cache is None:
        return get_movie_resolution(filepath)
    if filepath not in res_cache:
        res_cache[filepath] = get_movie_resolution(filepath)
    return res_cache[filepath]


def find_action_fcurve(anim_data, action, data_path):
    """Retourne la F-Curve à `data_path` dans `action`, en gérant les deux API :
    - Blender < 4.4 : les F-Curves sont directement sur action.fcurves.
    - Blender >= 4.4 : elles sont rangées dans un "channelbag" propre au
      slot assigné (système "Layered Actions" / slots). L'ancienne API
      action.fcurves a été entièrement retirée en Blender 5.0.
    """
    if bpy.app.version >= (4, 4, 0):
        action_slot = getattr(anim_data, "action_slot", None)
        if action_slot is None:
            return None
        from bpy_extras import anim_utils
        channelbag = anim_utils.action_get_channelbag_for_slot(action, action_slot)
        if channelbag is None:
            return None
        return channelbag.fcurves.find(data_path)
    else:
        return action.fcurves.find(data_path)


def rescale_animated_props(scene, base_struct, prop_factors):
    """Rescale les keyframes (co + poignées) des propriétés listées dans
    `prop_factors` (dict prop_name -> facteur), portées par `base_struct`
    (ex: strip.transform ou strip.crop). Voir find_action_fcurve() pour la
    gestion des deux API de F-Curves (legacy vs slots/channelbags 4.4+).

    Limitation connue : ne couvre que l'action active de la scène
    (scene.animation_data.action, sur son slot assigné). Une animation
    pilotée par une NLA strip non "tweakée" ou par un driver ne sera pas
    corrigée automatiquement.
    """
    anim_data = scene.animation_data
    action = anim_data.action if anim_data else None
    if action is None:
        return

    base_path = base_struct.path_from_id()
    for prop_name, factor in prop_factors.items():
        fcurve = find_action_fcurve(anim_data, action, f"{base_path}.{prop_name}")
        if fcurve is None:
            continue
        for kp in fcurve.keyframe_points:
            kp.co.y *= factor
            kp.handle_left.y *= factor
            kp.handle_right.y *= factor
        fcurve.update()


def swap_strip(context, strip, target_ext, dir_cache=None, res_cache=None):
    filepath = bpy.path.abspath(strip.filepath)
    folder = os.path.dirname(filepath)
    base_name = os.path.splitext(os.path.basename(filepath))[0]

    new_path = find_sibling_ci(folder, base_name, target_ext, dir_cache=dir_cache)
    if new_path is None:
        return False, f"File not found: {base_name}{target_ext} (dans {folder})"

    # Résolutions lues dynamiquement (plutôt que des constantes fixes
    # 1280x720/3840x2160) pour supporter d'autres caméras ou modes
    # d'enregistrement. On lit l'ancien fichier AVANT de changer le filepath.
    old_res = get_movie_resolution_cached(filepath, res_cache=res_cache)
    new_res = get_movie_resolution_cached(new_path, res_cache=res_cache)
    if old_res is None or new_res is None:
        return False, f"Résolution illisible pour : {base_name} ({os.path.basename(filepath)} ou {os.path.basename(new_path)})"

    scale_factor_x = old_res[0] / new_res[0]
    scale_factor_y = old_res[1] / new_res[1]

    strip.filepath = bpy.path.relpath(new_path)

    # Scale, offset ET crop sont exprimés en pixels/proportion de la résolution
    # source du strip. Quand on change LRF <-> MP4, la résolution source change,
    # donc il faut appliquer le même facteur à tous pour que le cadrage
    # (position + zoom + rognage) que l'utilisateur a réglé manuellement reste
    # identique à l'écran.
    #
    # Deux exceptions volontaires :
    # - rotation : un angle, indépendant de la résolution.
    # - origin_x/origin_y (point de pivot) : normalisés entre 0 et 1 (fraction
    #   de la taille du strip), donc déjà indépendants de la résolution source.
    t = strip.transform
    t.scale_x = t.scale_x * scale_factor_x
    t.scale_y = t.scale_y * scale_factor_y
    t.offset_x = t.offset_x * scale_factor_x
    t.offset_y = t.offset_y * scale_factor_y

    c = strip.crop
    c.min_x = round(c.min_x * scale_factor_x)
    c.max_x = round(c.max_x * scale_factor_x)
    c.min_y = round(c.min_y * scale_factor_y)
    c.max_y = round(c.max_y * scale_factor_y)

    # Corrige aussi les clés d'animation si ces propriétés sont keyframées.
    rescale_animated_props(context.scene, strip.transform, {
        "scale_x": scale_factor_x,
        "scale_y": scale_factor_y,
        "offset_x": scale_factor_x,
        "offset_y": scale_factor_y,
    })
    rescale_animated_props(context.scene, strip.crop, {
        "min_x": scale_factor_x,
        "max_x": scale_factor_x,
        "min_y": scale_factor_y,
        "max_y": scale_factor_y,
    })

    return True, f"OK: {os.path.basename(new_path)}"


def count_strips(context, ext, selected_only):
    return len(get_strips_by_ext(context, ext, selected_only))


# ── Opérateurs ────────────────────────────────────────────────────────────────

class SEQUENCER_OT_replace_lrf_mp4(bpy.types.Operator):
    bl_idname = "sequencer.replace_lrf_mp4"
    bl_label = "High Res"
    bl_description = "Replace all proxy clips with their high-resolution version (extensions configurable in add-on preferences)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        props = context.scene.dji_lrf_props
        proxy_ext, highres_ext = get_extensions(context)
        strips = get_strips_by_ext(context, proxy_ext, props.selected_only)
        if not strips:
            self.report({'WARNING'}, iface_("No proxy clip found."))
            return {'CANCELLED'}
        success, errors = 0, []
        dir_cache = {}
        res_cache = {}
        for strip in strips:
            ok, msg = swap_strip(context, strip, highres_ext, dir_cache=dir_cache, res_cache=res_cache)
            if ok:
                success += 1
            else:
                errors.append(msg)
        context.scene.frame_current = context.scene.frame_current
        for err in errors:
            self.report({'WARNING'}, err)
        if success:
            self.report({'INFO'}, iface_("{} clip(s) replaced: proxy -> high res.").format(success))
        else:
            self.report({'ERROR'}, iface_("No clip replaced."))
        return {'FINISHED'}


class SEQUENCER_OT_replace_mp4_lrf(bpy.types.Operator):
    bl_idname = "sequencer.replace_mp4_lrf"
    bl_label = "Proxy"
    bl_description = "Replace all high-resolution clips with their low-resolution proxy version (extensions configurable in add-on preferences)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        props = context.scene.dji_lrf_props
        proxy_ext, highres_ext = get_extensions(context)
        strips = get_strips_by_ext(context, highres_ext, props.selected_only)
        if not strips:
            self.report({'WARNING'}, iface_("No high-res clip found."))
            return {'CANCELLED'}
        success, errors = 0, []
        dir_cache = {}
        res_cache = {}
        for strip in strips:
            ok, msg = swap_strip(context, strip, proxy_ext, dir_cache=dir_cache, res_cache=res_cache)
            if ok:
                success += 1
            else:
                errors.append(msg)
        context.scene.frame_current = context.scene.frame_current
        for err in errors:
            self.report({'WARNING'}, err)
        if success:
            self.report({'INFO'}, iface_("{} clip(s) replaced: high res -> proxy.").format(success))
        else:
            self.report({'ERROR'}, iface_("No clip replaced."))
        return {'FINISHED'}


class SEQUENCER_OT_preview_lrf(bpy.types.Operator):
    bl_idname = "sequencer.preview_lrf_list"
    bl_label = "List proxy clips"
    bl_description = "Print the list of detected proxy clips to the console"
    bl_options = {'REGISTER'}

    def execute(self, context):
        props = context.scene.dji_lrf_props
        proxy_ext, _ = get_extensions(context)
        strips = get_strips_by_ext(context, proxy_ext, props.selected_only)
        if not strips:
            self.report({'WARNING'}, iface_("No proxy clip found."))
            return {'CANCELLED'}
        print(f"\n[DJI] {proxy_ext} clips detected:")
        for s in strips:
            name = os.path.basename(bpy.path.abspath(s.filepath))
            print(f"  * {name}  (track {s.channel}, frame {s.frame_start})")
        self.report({'INFO'}, iface_("{} proxy clip(s) detected - see console.").format(len(strips)))
        return {'FINISHED'}


# ── Préférences ───────────────────────────────────────────────────────────────

class DJIProxySwitcherPreferences(bpy.types.AddonPreferences):
    bl_idname = __name__

    proxy_ext: bpy.props.StringProperty(
        name="Proxy extension (low-res)",
        description="File extension used for the low-resolution proxy clips (e.g. DJI LRF)",
        default=".LRF",
    )
    highres_ext: bpy.props.StringProperty(
        name="High-res extension",
        description="File extension used for the high-resolution master clips (e.g. MP4)",
        default=".MP4",
    )

    def draw(self, context):
        layout = self.layout
        col = layout.column()
        col.prop(self, "proxy_ext")
        col.prop(self, "highres_ext")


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
        proxy_ext, highres_ext = get_extensions(context)

        # Compteurs
        box = layout.box()
        col = box.column(align=True)
        col.label(text=f"{proxy_ext}  <->  {highres_ext}", icon='FILE_MOVIE')
        n_proxy = count_strips(context, proxy_ext, selected_only)
        n_highres = count_strips(context, highres_ext, selected_only)
        col.label(text=iface_("Proxy ({}):  {} clip(s)").format(proxy_ext, n_proxy))
        col.label(text=iface_("High-res ({}):  {} clip(s)").format(highres_ext, n_highres))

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
    DJIProxySwitcherPreferences,
    DJILRFProperties,
    SEQUENCER_OT_replace_lrf_mp4,
    SEQUENCER_OT_replace_mp4_lrf,
    SEQUENCER_OT_preview_lrf,
    SEQUENCER_PT_dji_tools,
)


def register():
    # Tolère les classes déjà enregistrées : utile quand on relance le script
    # de test depuis l'éditeur de texte sans avoir appelé unregister() avant
    # (ex: fermeture du fichier .blend, crash, ou simple oubli).
    for cls in classes:
        try:
            bpy.utils.register_class(cls)
        except ValueError:
            pass

    if not hasattr(bpy.types.Scene, "dji_lrf_props"):
        bpy.types.Scene.dji_lrf_props = bpy.props.PointerProperty(type=DJILRFProperties)

    # Idem pour les traductions : si un run précédent (dans la même session
    # Blender, ex. __main__ pour un script lancé via Text Editor) les a déjà
    # enregistrées, on les désenregistre d'abord pour éviter le ValueError
    # "translations message cache already contains some data".
    try:
        bpy.app.translations.unregister(__name__)
    except Exception:
        pass
    bpy.app.translations.register(__name__, translations_dict)


def unregister():
    try:
        bpy.app.translations.unregister(__name__)
    except Exception:
        pass
    for cls in reversed(classes):
        try:
            bpy.utils.unregister_class(cls)
        except RuntimeError:
            pass
    if hasattr(bpy.types.Scene, "dji_lrf_props"):
        del bpy.types.Scene.dji_lrf_props


if __name__ == "__main__":
    register()
