#!/usr/bin/env python3
"""Generic Semarchy xDM .seml emission engine.

Consumes a *model definition* (entities / references / LOVs) plus a *config*, and writes the full
`.seml` source tree, following the ManufacturingAssets / FinanceKYC accelerator patterns. Reusable
across projects — it contains no project-specific data. See `generate-model.example.py` for how to
define a model and call `generate()`.

Requires: pyyaml (`pip install pyyaml`).
"""
import os, yaml, re

def short(qn): return qn.split(".")[-1]

class _Dumper(yaml.SafeDumper):
    # Never emit YAML anchors/aliases (`&id001` / `*id001`). The engine legitimately reuses the SAME nested
    # dict in two places (e.g. a form step that appears both at the stepper root and under a self-hierarchy
    # level), and PyYAML would then serialize the second occurrence as an alias. `sem-design build` and the
    # extension's schema validation both accept that today, but a `.seml` file is a source artifact that gets
    # read, diffed and hand-edited: an alias makes the second occurrence invisible, and it depends on every
    # downstream consumer implementing anchors. Always write the value out in full.
    def ignore_aliases(self, data): return True
def _str_presenter(dumper, data):
    style = None
    if "\n" in data:
        style = '|'
    elif data != "" and (re.match(r'^[+-]?[0-9]', data) or data.lower() in ('true','false','null','yes','no','on','off','~')):
        style = "'"
    return dumper.represent_scalar('tag:yaml.org,2002:str', data, style=style)
_Dumper.add_representer(str, _str_presenter)

_WRITTEN = []          # paths emitted by the current generate() run — fed to the language check

def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(yaml.dump(obj, Dumper=_Dumper, sort_keys=False, allow_unicode=True, width=100000, default_flow_style=False))
    _WRITTEN.append(path)


# ===========================================================================
# Design language
# ===========================================================================
# One model = ONE design language for the user-facing layer. Every built-in label the engine emits
# goes through L(<key>) and is resolved from this catalogue, so a generated model is never a mix of
# languages. Two layers, two rules:
#   * technical names (_name, physicalName, roleName, SemQL, LOV codes) -> ALWAYS English/ASCII,
#     whatever the design language: they become SQL identifiers and REST payload keys;
#   * user-facing labels (label / pluralLabel / description / documentation / validationLabel / ...)
#     -> the design language, 100% of them.
# `cfg["design_language"]` is MANDATORY: the choice is a structuring assumption that must be
# validated at specification time (§0.2 of the specification template), so the engine refuses to
# guess it. Add a language by adding a key here; override or extend any single entry per project
# with cfg["labels"] = {"act_create": "..."}.
_LABELS = {
    "en": {
        "retention_desc":        "Default data retention policy.",
        "match_exact_code":      "Exact code",
        "match_exact_code_desc": "Exact match on code ({code}).",
        "match_name_close":      "Normalized name match",
        "match_name_close_desc": "Match on normalized name — steward review.",
        "match_name_close_doc":  "Match on normalized name.",
        "matcher_desc":          "Matching strategy for {plural}.",
        "surv_default":          "Default rule",
        "surv_default_desc":     "Selects surviving values for {entity}.",
        "surv_default_doc":      "Default survivorship rule for {entity}.",
        "surv_id":               "ID survivorship rule",
        "surv_id_desc":          "Consolidates the identity of {entity} records.",
        "surv_id_doc":           "ID survivorship rule for {entity}.",
        "dups_manager":          "Manage {entity} duplicates",
        "dups_manager_desc":     "Duplicate management space for {entity}.",
        "id_column":             "Record id",
        "form_section_other":    "Other information",
        "form_section_generic":  "Information {n}",
        "action_set":            "{entity} actions",
        "act_create":            "Create",
        "act_edit":              "Edit",
        "act_mass_update":       "Mass update",
        "act_delete":            "Delete",
        "act_export":            "Export",
        "act_import":            "Import",
        "act_submit_validation": "Submit for validation",
        "act_direct_confirm":    "Direct confirmation",
        "act_review_confirm":    "Review and confirm duplicates",
        "act_merge_split":       "Merge or split",
        "act_review_sugg":       "Review suggestions",
        "act_explain_record":    "Explain record",
        "filter_suggested":      "Suggestions to validate",
        "filter_suggested_desc": "Records the application suggests bringing together as the same record, waiting for confirmation.",
        "filter_suspect":        "Suspect duplicates",
        "filter_suspect_desc":   "Records brought together automatically with a lower certainty, worth a review.",
        "hierarchy_children":    "{entity} children",
        "nav_suggested":         "{plural} — suggestions",
        "nav_suggested_long":    "{plural} — suggestions to validate",
        "nav_suggested_desc":    "{plural} the application suggests bringing together as the same record, waiting for someone to confirm.",
        "nav_suspect":           "{plural} — suspect duplicates",
        "nav_suspect_desc":      "{plural} that were brought together automatically but with a lower certainty, worth a review.",
        "app_root_folder":       "Root folder",
        "app_quick_links":       "Quick access",
        "app_search_desc":       "Search the master data",
        "app_mytasks_desc":      "My tasks",
        "app_browse_prefix":     "Browse",
        "app_import_label":      "Import",
        "app_import_folder":     "Data import",
        "app_admin":             "Administration",
        "app_admin_desc":        "Administrative tasks",
        "app_model_doc":         "Model documentation",
        "app_core_group":        "Master data",
        "app_ref_group":         "Reference data",
        "app_stewardship":       "Data stewardship",
        "app_stewardship_desc":  "Match & merge stewardship",
        "app_matching_review":   "Matching review",
        "app_errors":            "Records in error",
        "nav_errors":            "{plural} in error",
        "nav_errors_matching_desc": "{plural} rejected by a validation rule before consolidation (source records).",
        "nav_errors_basic_desc": "{plural} rejected by a validation rule when they were authored.",
        "wf_validation":         "{entity} validation",
        "wf_start":              "Submit for validation",
        "wf_review_task":        "Review and validate the {entity_lower}",
        "wf_approve":            "Approve",
        "wf_reject":             "Reject",
        "wf_publish":            "Publish",
        "wf_outgoing":           "Outgoing",
        "diagram_label":         "Model diagram",
        "diagram_desc":          "Entities and relationships.",
    },
    "fr": {
        "retention_desc":        "Politique de conservation des données par défaut.",
        "match_exact_code":      "Code exact",
        "match_exact_code_desc": "Correspondance exacte sur le code ({code}).",
        "match_name_close":      "Correspondance sur le nom normalisé",
        "match_name_close_desc": "Correspondance sur le nom normalisé — revue par le data steward.",
        "match_name_close_doc":  "Correspondance sur le nom normalisé.",
        "matcher_desc":          "Stratégie de rapprochement des {plural}.",
        "surv_default":          "Règle par défaut",
        "surv_default_desc":     "Sélectionne les valeurs survivantes de {entity}.",
        "surv_default_doc":      "Règle de survivance par défaut de {entity}.",
        "surv_id":               "Règle de survivance de l'identifiant",
        "surv_id_desc":          "Consolide l'identité des enregistrements {entity}.",
        "surv_id_doc":           "Règle de survivance de l'identifiant de {entity}.",
        "dups_manager":          "Gérer les doublons {entity}",
        "dups_manager_desc":     "Espace de gestion des doublons de {entity}.",
        "id_column":             "Identifiant de l'enregistrement",
        "form_section_other":    "Autres informations",
        "form_section_generic":  "Informations {n}",
        "action_set":            "Actions {entity}",
        "act_create":            "Créer",
        "act_edit":              "Modifier",
        "act_mass_update":       "Mise à jour en masse",
        "act_delete":            "Supprimer",
        "act_export":            "Exporter",
        "act_import":            "Importer",
        "act_submit_validation": "Soumettre à validation",
        "act_direct_confirm":    "Confirmation directe",
        "act_review_confirm":    "Revoir et confirmer les doublons",
        "act_merge_split":       "Fusionner ou séparer",
        "act_review_sugg":       "Revoir les suggestions",
        "act_explain_record":    "Expliquer l'enregistrement",
        "filter_suggested":      "Suggestions à valider",
        "filter_suggested_desc": "Enregistrements que l'application propose de regrouper comme un même enregistrement, en attente de confirmation.",
        "filter_suspect":        "Doublons suspects",
        "filter_suspect_desc":   "Enregistrements regroupés automatiquement avec une certitude plus faible, à revoir.",
        "hierarchy_children":    "{entity} rattachés",
        "nav_suggested":         "{plural} — suggestions",
        "nav_suggested_long":    "{plural} — suggestions à valider",
        "nav_suggested_desc":    "{plural} que l'application propose de regrouper comme un même enregistrement, en attente de confirmation.",
        "nav_suspect":           "{plural} — doublons suspects",
        "nav_suspect_desc":      "{plural} regroupés automatiquement avec une certitude plus faible, à revoir.",
        "app_root_folder":       "Dossier racine",
        "app_quick_links":       "Accès rapide",
        "app_search_desc":       "Rechercher dans le référentiel",
        "app_mytasks_desc":      "Mes tâches",
        "app_browse_prefix":     "Consulter",
        "app_import_label":      "Importer",
        "app_import_folder":     "Import de données",
        "app_admin":             "Administration",
        "app_admin_desc":        "Tâches administratives",
        "app_model_doc":         "Documentation du modèle",
        "app_core_group":        "Référentiel",
        "app_ref_group":         "Données de référence",
        "app_stewardship":       "Gouvernance des données",
        "app_stewardship_desc":  "Gouvernance du rapprochement et de la fusion",
        "app_matching_review":   "Revue des rapprochements",
        "app_errors":            "Enregistrements en erreur",
        "nav_errors":            "{plural} en erreur",
        "nav_errors_matching_desc": "{plural} rejetés par une règle de validation avant consolidation (enregistrements source).",
        "nav_errors_basic_desc": "{plural} rejetés par une règle de validation lors de leur saisie.",
        "wf_validation":         "Validation {entity}",
        "wf_start":              "Soumettre à validation",
        "wf_review_task":        "Revoir et valider le {entity_lower}",
        "wf_approve":            "Valider",
        "wf_reject":             "Rejeter",
        "wf_publish":            "Publier",
        "wf_outgoing":           "Sortie",
        "diagram_label":         "Diagramme du modèle",
        "diagram_desc":          "Entités et relations.",
    },
}

def _resolve_labels(cfg):
    """Return (lang, L) where L(key, **fmt) yields the built-in label in the design language."""
    lang = cfg.get("design_language")
    if not lang:
        raise ValueError(
            "cfg['design_language'] is required - the design language is a structuring assumption "
            "that must be validated at specification time (section 0.2 of the specification template), not "
            f"guessed by the generator. Set it to one of: {', '.join(sorted(_LABELS))}.")
    lang = lang.strip().lower()[:2]
    if lang not in _LABELS:
        raise ValueError(f"cfg['design_language'] = {cfg['design_language']!r}: unknown language. "
                         f"Known: {', '.join(sorted(_LABELS))}. Add a catalogue entry in seml_engine._LABELS, "
                         "or supply every built-in label via cfg['labels'].")
    catalogue = dict(_LABELS[lang]); catalogue.update(cfg.get("labels", {}))
    def L(key, **fmt):
        s = catalogue[key]
        return s.format(**fmt) if fmt else s
    return lang, L


# --- Language check (heuristic) --------------------------------------------
# The CLI build is GREEN on a model whose labels mix two languages, so nothing in the toolchain
# catches the most reported generation defect. These marker word lists are deliberately made of
# words that exist in ONE of the two languages only (no "import", "administration", "contact",
# "type", "format", "date"... which are identical in both and would produce false positives).
# Markers are ≥3 characters on purpose: 2-letter function words ("le", "du", "of", "is") are too weak
# a signal and misfire on codes and acronyms — "SA" (Société Anonyme) read as the French "sa".
_LANG_MARKERS = {
    "fr": {"les","des","aux","une","dans","avec","sans","pour","sur","est","sont",
           "être","été","doit","cette","ces","son","ses","leur","leurs","par","qui","que","quand",
           "données","donnée","doublons","doublon","enregistrement","enregistrements","créer","modifier",
           "supprimer","gérer","revoir","valider","fusionner","séparer","rechercher","tâches","tâche",
           "référentiel","niveau","masse","règle","défaut","identifiant","autres","informations"},
    "en": {"the","and","with","without","for","are","been","must","this","these","those",
           "their","which","when","from","duplicate","duplicates","create",
           "edit","delete","manage","review","merge","split","search","tasks","task","default","rule",
           "other","information","suggests","waiting","together","browse","lower","worth","stewardship"},
}
# Deliberately NOT markers: MDM loanwords that French professional usage borrows as-is ("data",
# "record", "master", "golden", "matching", "steward") — a French model legitimately labels a role
# "Data Steward". Same reason "import", "export", "administration", "documentation", "contact",
# "type", "format", "date" are absent: identical in both languages.
_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)
# Properties holding user-facing text (checked against the design language) and technical identifiers
# (checked for non-ASCII, which breaks SQL/REST portability whatever the design language).
_LABEL_KEYS = ("label","pluralLabel","description","documentation","validationLabel","title",
               "applicationTitle","fromRoleLabel","fromRolePluralLabel","toRoleLabel",
               "businessViewLabelOverride","tableDisplayCardColumnLabel")
_TECH_KEYS  = ("_name","_package","physicalName","physicalTableName","physicalColName",
               "toRolePhysicalName","roleName","code","attributeName","transitionPath")

def _guess_lang(text):
    """Return the language whose marker words dominate in `text`, or None if undecided."""
    if len(text) < 3 or text.isupper(): return None        # codes and acronyms carry no language
    words = {w.lower() for w in _WORD_RE.findall(text) if len(w) >= 3}
    scores = {lg: len(words & mk) for lg, mk in _LANG_MARKERS.items()}
    best = max(scores, key=scores.get)
    if scores[best] == 0: return None
    return best if all(scores[best] > s for lg, s in scores.items() if lg != best) else None

def check_language(lang, paths=None, quiet=False):
    """Report labels that do not look like the design language, and non-ASCII technical names.

    Heuristic and deliberately conservative: it flags a label only when the marker words of another
    known language strictly dominate. Short or neutral labels ("Import", "Contact") are silent.
    Returns (label_findings, tech_findings) as lists of (path, key, value).
    """
    labels, tech = [], []
    for p in (paths if paths is not None else _WRITTEN):
        try:
            with open(p, encoding="utf-8") as f: doc = yaml.safe_load(f)
        except Exception: continue
        def walk(node):
            if isinstance(node, dict):
                for k, v in node.items():
                    if isinstance(v, str) and v.strip():
                        if k in _LABEL_KEYS:
                            g = _guess_lang(v)
                            if g and g != lang: labels.append((p, k, v, g))
                        elif k in _TECH_KEYS and any(ord(c) > 127 for c in v):
                            tech.append((p, k, v, "non-ascii"))
                    else: walk(v)
            elif isinstance(node, list):
                for it in node: walk(it)
        walk(doc)
    if not quiet:
        if not labels and not tech:
            print(f"Language check (design_language = {lang}): OK - no mixed-language label detected.")
        else:
            print(f"Language check (design_language = {lang}): {len(labels)} suspect label(s), "
                  f"{len(tech)} non-ASCII technical name(s)")
            for p, k, v, why in labels + tech:
                print(f"  [{why}] {os.path.relpath(p)} :: {k} = {v!r}")
            if tech:
                print("  -> technical names must be English/ASCII (SQL identifiers, REST payload keys).")
            if labels:
                print("  -> pass the missing wording through cfg['labels'] or fix the model definition; "
                      "the CLI build stays green on a mixed-language model.")
    return labels, tech


_RETENTION_DEFAULTS = {"Type": "FOREVER", "Duration": 1, "Unit": "YEAR"}
_RETENTION_KEYS = [f"{fam}{suffix}" for fam in ("history", "deletions", "sourceData", "sourceErrors")
                   for suffix in ("Type", "Duration", "Unit")]
def _rp_default(rp, key):
    """The model-wide value for a retention property, so a per-entity entry can inherit it."""
    for suffix, default in _RETENTION_DEFAULTS.items():
        if key.endswith(suffix): return rp.get(key, default)
    return None


def generate(model, cfg, extra_workflows=None):
    """model = {entities, referenceRels, lovTypes} ; cfg = dict (see generate-model.example.py).
    extra_workflows = optional list of pre-built Workflow dicts to write verbatim."""
    del _WRITTEN[:]                                  # fresh emission list for the language check
    LANG, L = _resolve_labels(cfg)                   # design language (mandatory) — see §Design language
    PKG = cfg["pkg"]; SRC = cfg["src"]
    FUZZY = cfg.get("fuzzy", {})
    PUBLISHERS = cfg.get("publishers", [])
    WORKFLOW_ENTITIES = cfg.get("workflow_entities", [])
    FORM_LAYOUT = cfg.get("form_layout", {})
    CORE = cfg.get("core", [])
    REFERENCE_ENT = cfg.get("reference_ent", [])
    COLORS = cfg.get("diagram_colors", {})
    APP = cfg.get("app", {})
    GRANTS = cfg.get("grants", [])
    EXTRA_LOVS = cfg.get("extra_lovs", [])
    WORKFLOW_ACTIONS = cfg.get("workflow_actions", {})
    HIERARCHY_VIEWS = cfg.get("hierarchy_views", [])
    HIERARCHY_LABELS = cfg.get("hierarchy_labels", {})
    # Fuzzy entities exposed in the data-stewardship "Matching review" nav folder (native match metadata).
    MATCHING_REVIEW = APP.get("matching_review", [])
    # "INLINE" (default) puts the built-in review filters on the entity's standard business view;
    # "DEDICATED" emits a separate matching-review business view over a stewardship collection that exposes
    # the native match metadata as columns. Entities whose validation errors get an app entry point.
    REVIEW_MODE = APP.get("matching_review_view", "INLINE").upper()
    ERROR_VIEWS = APP.get("error_views", [])
    # PII / sensitive-attribute registry: {entity: [attr,...]}. There is NO native PII flag in the .seml
    # schema, so the engine tags each listed attribute's documentation with a canonical marker (default
    # "[PII]") — sensitive attributes are then visibly flagged in the model tree, the generated model
    # documentation and any catalog export. Masking/no-access is enforced separately via attribute privilege
    # grants (attributePrivGrants); driving both from this one registry keeps identification and enforcement
    # in sync (RFI 3.2 feeds 3.3).
    PII = cfg.get("pii_attributes", {})
    PII_TAG = cfg.get("pii_tag", "[PII]")
    # Per-attribute form-widget override. Two accepted shapes, per attribute:
    #   * a bare string  -> the field `_type` only ("ImageField", "TextAreaField"…);
    #   * a dict         -> {"type": <FieldType>, plus any field property to set/override:
    #                        dataType, useCustomLabel, label, componentProperties, …}.
    # The dict form is what a Binary attribute needs (an image -> ImageField/BINARY; a document ->
    # ObjectField + componentProperties). Emitting the dict as the `_type` value builds a form whose
    # element has no real `_type`, and the CLI then dies with "Cannot read properties of undefined
    # (reading '_type')" in FormValidator.exploreFormElements — see make_field().
    FIELD_WIDGETS = cfg.get("field_widgets", {})
    COMPUTED_FIELDS = cfg.get("computed_fields", {})
    DISPLAY_TEXT = cfg.get("display_text", {})   # {entity: SemQL text expression for the display card}
    AVATAR_ATTR  = cfg.get("avatar_attribute", {})  # {entity: Binary attribute driving the display-card avatar}
    # {entity: SemQL expression returning an image URL} — a status-driven avatar (e.g. a red badge for
    # retired records). The DisplayCard schema has NO color property, so swapping the avatar image by
    # expression is THE way to make the card itself read as status, everywhere cards render
    # (collections, hierarchy tree nodes, pickers). Keep an ELSE with the entity's normal icon.
    AVATAR_URL_EXPR = cfg.get("avatar_url_expr", {})
    FORM_COLLECTIONS = cfg.get("form_collections", {})
    # Conditional banner sections at the TOP of an entity's form (before the first layout section):
    # cfg["form_banners"] = {entity: [{_name, visible: <SemQL condition>, text: <SemQL expression
    # returning markdown>, label?}]}. Realized as a FormSection with visibleValue/SEMQL wrapping a
    # read-only MarkdownField — the platform's way to surface a record-state notice on the form.
    # Only applies to entities with a form_layout (the banner prepends to its sections).
    FORM_BANNERS = cfg.get("form_banners", {})
    lov_prefix = f"{PKG}.list_of_values."

    def is_lov(dt): return isinstance(dt, str) and dt.startswith(lov_prefix)
    # A User-Defined Type is an alias over a base datatype (an IBAN or an email IS a String). Resolve it,
    # otherwise every UDT-typed attribute looks "non-text" and gets treated like a complex type.
    udt_prefix = f"{PKG}.user_defined_types."
    UDT_BASE = {f"{udt_prefix}{u['_name']}": u["dataType"] for u in model.get("udts", [])}
    def base_type(dt): return UDT_BASE.get(dt, dt)
    def col_datatype(dt):
        if is_lov(dt): return "STRING"
        return {"String":"STRING","Integer":"INTEGER","LongInteger":"INTEGER","Decimal":"DECIMAL",
                "Date":"DATE","Boolean":"BOOLEAN","Timestamp":"DATE"}.get(dt, "STRING")
    def field_type(dt, is_ref=False):
        if is_ref: return "ReferenceField"
        if dt == "Boolean": return "CheckboxField"
        if dt in ("Date","Timestamp"): return "DateField"
        return "TextField"
    def column_type(dt, is_ref=False, is_id=False):
        if is_ref: return "ReferenceColumn"
        if is_id: return "IdColumn"
        if dt == "Boolean": return "CheckboxColumn"
        if dt in ("Date","Timestamp"): return "DateColumn"
        return "TextColumn"

    ENT = {short(e["qualifiedName"]): e for e in model["entities"]}
    REFS = model["referenceRels"]
    OUT_REFS = {}
    for r in REFS:
        OUT_REFS.setdefault(short(r["fromEntity"]), []).append(r)
    allents = list(ENT.keys())

    # ---------------- LOVs ----------------
    for lov in model.get("lovTypes", []) + EXTRA_LOVS:
        name = lov["_name"] if "_name" in lov else short(lov["qualifiedName"])
        _write(os.path.join(SRC, "list_of_values", f"{name}.LOVType.seml"), {
            "_package": f"{PKG}.list_of_values", "_type": "LOVType", "_name": name,
            "label": lov.get("label", name), "description": lov.get("description","") or "",
            "length": lov.get("length", 10),
            "lovValues": [{"code": v["code"], "label": v.get("label", v["code"]), "description": v.get("description","") or ""}
                          for v in lov.get("lovValues", [])],
        })

    # ---------------- Model descriptor (root) ----------------
    # SEML version switch. sem-design 2.x renamed exactly three top-level types (validated against the
    # 2.0.0 CLI's embedded schemas — everything else, property names included, is unchanged):
    #   Model -> DataProductProfile, ModelJob -> CertificationJob, ModelPrivGrant -> DataProductPrivGrant.
    # A 1.x-shaped model fails a 2.x build with "Missing mandatory model file" on EVERY file plus
    # "no data product profile found" — that signature means the root descriptor's _type is wrong, not
    # that files are missing. cfg["seml_version"] = "2.0" emits the new names; default stays 1.x.
    SEML2 = str(cfg.get("seml_version", "1.0")).startswith("2")
    T_MODEL = "DataProductProfile" if SEML2 else "Model"
    T_JOB = "CertificationJob" if SEML2 else "ModelJob"
    T_GRANT = "DataProductPrivGrant" if SEML2 else "ModelPrivGrant"
    _write(os.path.join(SRC, f"{PKG}.{T_MODEL}.seml"), {
        "_package": PKG, "_type": T_MODEL, "_name": PKG,
        "label": cfg.get("app", {}).get("label", PKG),
        "description": cfg.get("diagram", {}).get("description", f"{PKG} model"),
        "modelConfiguration": {"type": cfg.get("databaseType", "POSTGRESQL")}})

    # ---------------- Default data retention policy (mandatory) ----------------
    rp = cfg.get("retention_policy", {})
    _write(os.path.join(SRC, "data_retention_policies", "DefaultRetention.DataRetentionPolicy.seml"), {
        "_package": f"{PKG}.data_retention_policies", "_type": "DataRetentionPolicy", "_name": "DefaultRetention",
        "description": rp.get("description", L("retention_desc")),
        "historyType": rp.get("historyType", "FOREVER"), "historyDuration": rp.get("historyDuration", 1), "historyUnit": rp.get("historyUnit", "YEAR"),
        "deletionsType": rp.get("deletionsType", "FOREVER"), "deletionsDuration": rp.get("deletionsDuration", 1), "deletionsUnit": rp.get("deletionsUnit", "YEAR"),
        "sourceDataType": rp.get("sourceDataType", "FOREVER"), "sourceDataDuration": rp.get("sourceDataDuration", 1), "sourceDataUnit": rp.get("sourceDataUnit", "YEAR"),
        "sourceErrorsType": rp.get("sourceErrorsType", "FOREVER"), "sourceErrorsDuration": rp.get("sourceErrorsDuration", 1), "sourceErrorsUnit": rp.get("sourceErrorsUnit", "YEAR"),
        # Per-entity overrides (schema: entityRetentions[] = {entity, + the SAME four type/duration/unit
        # triplets}). The schema demands the COMPLETE set on each entry — a partial override is rejected
        # ('Missing property "sourceErrorsType"') — so restate only what differs and inherit the rest from
        # the model-wide policy above. cfg["retention_policy"]["entities"] = {entity: {historyDuration: 10}}.
        # Type enum is DEFAULT | FOREVER | NEVER | PERIOD (there is no "DURATION").
        **({"entityRetentions":[{"entity":f"{PKG}.entities.{en}.{en}",
                                 **{k: props.get(k, _rp_default(rp, k)) for k in _RETENTION_KEYS}}
                                for en, props in rp["entities"].items()]} if rp.get("entities") else {})})

    # ---------------- User-Defined Types ----------------
    for udt in model.get("udts", []):
        name = udt["_name"]
        obj = {"_package": f"{PKG}.user_defined_types", "_type": "UserDefinedType", "_name": name,
               "label": udt.get("label", name), "description": udt.get("description","") or udt.get("label",name),
               "dataType": udt["dataType"]}
        for k in ("length","precision","scale"):
            if udt.get(k) is not None: obj[k] = udt[k]
        _write(os.path.join(SRC, "user_defined_types", f"{name}.UserDefinedType.seml"), obj)

    # ---------------- Complex Types ----------------
    def _ct_attr(a):
        name = a["_name"]; dt = a["dataType"]
        at = {"_type":"EntityAttribute","_name":name,"label":a.get("label",name),
              "physicalName":a.get("physicalName", name.upper()[:25]),"dataType":dt,
              "mandatory":bool(a.get("mandatory",False)),"searchable":a.get("searchable",True)}
        for k in ("length","precision","scale"):
            if a.get(k) is not None: at[k]=a[k]
        if a.get("mandatory"): at["mandatoryValidationScope"]=a.get("mandatoryValidationScope","PRE_CONSO")
        if isinstance(dt,str) and dt.startswith(lov_prefix): at["lovValidationScope"]=a.get("lovValidationScope","PRE_CONSO")
        desc=a.get("description","") or a.get("label",name); at["description"]=desc; at["documentation"]=desc
        return at
    for ct in model.get("complexTypes", []):
        name = ct["_name"]
        obj = {"_package": f"{PKG}.complex_types", "_type": "ComplexType", "_name": name,
               "label": ct.get("label", name), "description": ct.get("description","") or ct.get("label",name),
               "attributes": [_ct_attr(a) for a in ct.get("attributes", [])]}
        if ct.get("displayNameAttributes"):
            obj["displayName"] = {"_type":"ComplexTypeDisplayName","_name":"DisplayName",
                "separator": ct.get("displaySeparator"," "),
                "displayNameAttributes":[{"attribute":f"{PKG}.complex_types.{name}.{an}"}
                                         for an in ct["displayNameAttributes"]]}
        _write(os.path.join(SRC, "complex_types", f"{name}.ComplexType.seml"), obj)

    # ---------------- Entities (+ enrichers, validations, match&merge) ----------------
    def entity_attribute(a, ename):
        name = short(a["qualifiedName"]); dt = a["abstractAtomicType"]
        at = {"_type":"EntityAttribute","_name":name,"label":a.get("label",name),
              "physicalName":a.get("physicalColName", name.upper()[:25]),"dataType":dt}
        if a.get("length") is not None: at["length"]=a["length"]
        # Integer/LongInteger REQUIRE a `precision` (build fails "The precision attribute is required")
        # — supply a safe default when the model definition omits it.
        if a.get("precision") is not None: at["precision"]=a["precision"]
        elif dt in ("Integer","LongInteger"): at["precision"]=18
        if a.get("scale") is not None: at["scale"]=a["scale"]
        mand = a.get("mandatory", False); at["mandatory"]=bool(mand)
        if mand: at["mandatoryValidationScope"]=a.get("mandatoryValidationScope","PRE_CONSO")
        if is_lov(dt): at["lovValidationScope"]=a.get("lovValidationScope","PRE_CONSO")
        if a.get("multiValued"): at["multiValued"]=True
        at["searchable"]=a.get("searchable", True)
        desc=a.get("description","") or a.get("label",name)
        if name in PII.get(ename, []) and not desc.startswith(PII_TAG):   # flag PII/sensitive in the model
            desc=f"{PII_TAG} {desc}"
        at["description"]=desc; at["documentation"]=desc
        return at

    for ename, e in ENT.items():
        pk = e["pkAttributes"][0]; pk_name = short(pk["qualifiedName"]); pk_mode = pk.get("idGenerationType","MANUAL")
        pk_attr = {"_type":"EntityAttribute","_name":pk_name,"label":pk.get("label",pk_name),
                   "physicalName":pk.get("physicalColName", pk_name.upper()[:25]),"dataType":pk["abstractAtomicType"],
                   "mandatory":True,"mandatoryValidationScope":"PRE_CONSO","searchable":True,
                   "description":pk.get("description","") or pk.get("label",pk_name),
                   "documentation":pk.get("description","") or pk.get("label",pk_name)}
        if pk.get("precision") is not None: pk_attr["precision"]=pk["precision"]
        if pk.get("length") is not None: pk_attr["length"]=pk["length"]
        attrs = [pk_attr] + [entity_attribute(a, ename) for a in e.get("atomicAttributes", [])]
        desc = e.get("description","") or e.get("label", ename)
        fuzzy = ename in FUZZY
        obj = {"_package": f"{PKG}.entities.{ename}","_type":"Entity","_name":ename,
               "label":e.get("label",ename),"pluralLabel":e.get("pluralLabel",ename),
               "entityType":"FUZZY_MATCHED" if fuzzy else e.get("entityType","BASIC"),
               "physicalTableName":e.get("physicalTableName", ename.upper()[:25]),
               "iconUrl":e.get("iconUrl","images://mdi/book.svg"),"description":desc,"documentation":desc,
               "historizeGolden":e.get("historizeGolden",False),"historizeMaster":e.get("historizeMaster",False),
               "enableDelete":e.get("enableDelete",True),"attributes":attrs,
               "primaryKey": f"{PKG}.entities.{ename}.{ename}.{pk_name}"}
        etype = obj["entityType"]; id_matched = etype == "ID_MATCHED"
        if fuzzy:
            obj["sourceIdGeneration"]={"mode":"MANUAL","startWith":1}
            obj["goldenIdGeneration"]={"mode":"SEQUENCE","startWith":1}
            fc = FUZZY[ename]
            if fc.get("rules"):
                rules=[]
                for r in fc["rules"]:
                    rd={"_type":"SemQLMatchRule","_name":r["_name"],"label":r.get("label",r["_name"]),
                        "color":r.get("color","md:green 800"),"condition":r["condition"],"matchScore":r.get("matchScore",100),
                        "description":r.get("description","") or r.get("label",r["_name"]),
                        "documentation":r.get("description","") or r.get("label",r["_name"])}
                    if r.get("binning"): rd["binningExpressions"]=[{"expression":b} for b in r["binning"]]
                    if r.get("usingMatchOn"):
                        rd["usingMatchOn"]=True; rd["matchOnExpression"]=r["matchOnExpression"]
                    rules.append(rd)
            else:
                code=fc["code_attr"]; norm=fc.get("norm_attr")
                rules=[{"_name":"ExactCode","_type":"SemQLMatchRule","label":L("match_exact_code"),"color":"md:green 800",
                        "description":L("match_exact_code_desc",code=code),"documentation":L("match_exact_code_desc",code=code),
                        "condition":f"Record1.{code} = Record2.{code}","matchScore":100}]
                if norm:
                    rules.append({"_name":"NameClose","_type":"SemQLMatchRule","label":L("match_name_close"),"color":"md:amber 700",
                        "description":L("match_name_close_desc"),"documentation":L("match_name_close_doc"),
                        "condition":f"Record1.{norm} = Record2.{norm}","matchScore":70})
            thr=fc.get("mergeThreshold",90)
            obj["matcher"]={"_type":"SemQLMatcher","_name":f"{ename}Matcher",
                "description":L("matcher_desc",plural=e.get('pluralLabel',ename)),"matchRules":rules,
                "useTransitiveMatchScore":fc.get("transitive",True),"useMultiIterationGrouping":fc.get("multiIteration",True),
                "mergeThresholdNewGroup":thr,"mergeThresholdMergingUnconfirmed":thr,"mergeThresholdMergingConfirmed":thr,
                "mergeThresholdMergingConfirmedWithUnconfirmed":thr,"mergeThresholdMergingUnconfirmedWithNewMasters":thr,
                "mergeThresholdMergingConfirmedWithNewMasters":thr,"mergeThresholdRemergingPreviouslySplit":100,
                "autoConfirmGoldenThreshold":fc.get("autoConfirmGoldenThreshold",100),"autoConfirmSingletons":fc.get("autoConfirmSingletons",False)}
        elif id_matched:
            obj["sourceIdGeneration"]={"mode":"MANUAL"}
        elif pk_mode == "SEQUENCE":
            obj["sourceIdGeneration"]={"mode":"SEQUENCE","startWith":pk.get("idSequenceStartsWith",1)}
        else:
            obj["sourceIdGeneration"]={"mode":"MANUAL"}
        _write(os.path.join(SRC,"entities",ename,f"{ename}.Entity.seml"), obj)

        # survivorship rules: custom list, or defaults for fuzzy / id-matched entities
        surv = e.get("survivorship")
        if surv:
            for s in surv:
                kind = s.get("kind","STANDARD")
                if kind == "ID":
                    d={"_package":f"{PKG}.entities.{ename}.survivorship_rules","_type":"IDSurvivorshipRule","_name":s["_name"],
                       "entity":f"{PKG}.entities.{ename}.{ename}","label":s.get("label",s["_name"]),
                       "description":s.get("description","") or s.get("label",s["_name"]),"documentation":s.get("description","") or s.get("label",s["_name"]),
                       "consolidationStrategy":s.get("strategy","CUSTOM_RANKING"),"consolidationSkipNulls":s.get("skipNulls",False)}
                    if s.get("orderBy"): d["consolidationOrderByExpression"]=s["orderBy"]
                    if s.get("publishers"): d["publisherRankings"]=[{"_type":"ConsoPublisherRanking","publisher":f"{PKG}.publishers.{p}"} for p in s["publishers"]]
                    _write(os.path.join(SRC,"entities",ename,"survivorship_rules",f"{s['_name']}.IDSurvivorshipRule.seml"), d)
                else:
                    d={"_package":f"{PKG}.entities.{ename}.survivorship_rules","_type":"StandardSurvivorshipRule","_name":s["_name"],
                       "entity":f"{PKG}.entities.{ename}.{ename}","label":s.get("label",s["_name"]),
                       "description":s.get("description","") or s.get("label",s["_name"]),"documentation":s.get("description","") or s.get("label",s["_name"]),
                       "defaultRule":s.get("defaultRule",False),"consolidationStrategy":s.get("strategy","CUSTOM_RANKING"),
                       "consolidationSkipNulls":s.get("skipNulls",False),"overrideStrategy":s.get("override","UNTIL_CONSOLIDATED_VAL_CHANGE")}
                    if s.get("attributes"): d["attributes"]=[{"attributeName":a} for a in s["attributes"]]
                    if s.get("orderBy"): d["consolidationOrderByExpression"]=s["orderBy"]
                    if s.get("publishers"): d["publisherRankings"]=[{"_type":"ConsoPublisherRanking","publisher":f"{PKG}.publishers.{p}"} for p in s["publishers"]]
                    if s.get("override")=="WITH_DECAY":
                        d["overrideDecayTimeDuration"]=s.get("decayDuration",30); d["overrideDecayTimeUnit"]=s.get("decayUnit","DAYS")
                    _write(os.path.join(SRC,"entities",ename,"survivorship_rules",f"{s['_name']}.StandardSurvivorshipRule.seml"), d)
        elif fuzzy or id_matched:
            _write(os.path.join(SRC,"entities",ename,"survivorship_rules","DefaultRule.StandardSurvivorshipRule.seml"), {
                "_package":f"{PKG}.entities.{ename}.survivorship_rules","_type":"StandardSurvivorshipRule","_name":"DefaultRule",
                "entity":f"{PKG}.entities.{ename}.{ename}","label":L("surv_default"),
                "description":L("surv_default_desc",entity=ename),"documentation":L("surv_default_doc",entity=ename),
                "defaultRule":True,"consolidationStrategy":"CUSTOM_RANKING","consolidationSkipNulls":False,
                "overrideStrategy":"UNTIL_CONSOLIDATED_VAL_CHANGE"})
            _write(os.path.join(SRC,"entities",ename,"survivorship_rules","IdSurvivorshipRule.IDSurvivorshipRule.seml"), {
                "_package":f"{PKG}.entities.{ename}.survivorship_rules","_type":"IDSurvivorshipRule","_name":"IdSurvivorshipRule",
                "entity":f"{PKG}.entities.{ename}.{ename}","label":L("surv_id"),
                "description":L("surv_id_desc",entity=ename),"documentation":L("surv_id_doc",entity=ename),
                "consolidationStrategy":"CUSTOM_RANKING","consolidationSkipNulls":False})

        if fuzzy:
            _write(os.path.join(SRC,"entities",ename,"dups_managers",f"Manage{ename}Dups.DupsManager.seml"), {
                "_package":f"{PKG}.entities.{ename}.dups_managers","_type":"DupsManager","_name":f"Manage{ename}Dups",
                "label":L("dups_manager",entity=ename),"description":L("dups_manager_desc",entity=ename),
                "entity":f"{PKG}.entities.{ename}.{ename}","enableMasterValuePicking":True,
                "displayCard":f"{PKG}.entities.{ename}.display_cards.{ename}DisplayCard",
                "formTab":f"{PKG}.entities.{ename}.forms.{ename}Form.{ename}",
                "tableViewCollection":f"{PKG}.entities.{ename}.collection_views.{ename}CollectionView",
                "collectionView":f"{PKG}.entities.{ename}.collection_views.{ename}CollectionView",
                "checkoutCustomSortEnabled":False,"checkoutUserDefinedSortEnabled":True,"checkoutDefaultDisplayType":"TABLE",
                "checkoutDisplayGridAllowed":False,"checkoutDisplayListAllowed":True,"checkoutDisplayTableAllowed":True})

        for en in e.get("enrichers", []):
            enn = short(en["qualifiedName"]) if "qualifiedName" in en else en["_name"]
            etp = en.get("_type","SemQLEnricher")
            base={"_package":f"{PKG}.entities.{ename}.enrichers","_name":enn,"_type":etp,
                  "entity":f"{PKG}.entities.{ename}.{ename}","label":en.get("label",enn),
                  "description":en.get("description") or en.get("label",enn),   # enrichers accept description, NOT documentation
                  "enricherExecutionScope":en.get("enricherExecutionScope","PRE_CONSO")}
            if en.get("condition"): base["condition"]=en["condition"]
            if etp == "SemQLEnricher":
                base["semQlEnricherExpressions"]=[{"attributeName":x["attributeName"],"expression":x["expression"]} for x in en.get("semQlEnricherExpressions",[])]
            else:  # JavaPluginEnricher / RestClientEnricher
                base["pluginId"]=en.get("pluginId","")
                if en.get("pluginInputs"): base["pluginInputs"]=[{"inputName":x["inputName"],"expression":x["expression"]} for x in en["pluginInputs"]]
                if en.get("pluginOutputs"): base["pluginOutputs"]=[{"outputName":x["outputName"],"attributeName":x["attributeName"]} for x in en["pluginOutputs"]]
                if en.get("pluginParams"): base["pluginParams"]=[{"paramName":x["paramName"],"value":x["value"]} for x in en["pluginParams"]]
                base["onErrorBehavior"]=en.get("onErrorBehavior","SKIP_RECORDS")
                base["numberOfRetry"]=en.get("numberOfRetry",0); base["processingBatchSize"]=en.get("processingBatchSize",200); base["threadPoolSize"]=en.get("threadPoolSize",1)
                if en.get("enricherCache"): base["enricherCache"]=en["enricherCache"]
            _write(os.path.join(SRC,"entities",ename,"enrichers",f"{enn}.{etp}.seml"), base)

        for v in e.get("validations", []):
            vtp = v.get("_type","SemQLValidation")
            base={"_package":f"{PKG}.entities.{ename}.validations","_name":v["_name"],"_type":vtp,
                  "entity":f"{PKG}.entities.{ename}.{ename}","label":v.get("label",v["_name"]),
                  "description":v.get("description") or v.get("validationLabel") or v.get("label",v["_name"]),  # accepts description, NOT documentation
                  "validationScope":v.get("validationScope","PRE_CONSO"),
                  "validationLabel":v.get("validationLabel", v.get("label",v["_name"]))}
            if vtp == "SemQLValidation":
                base["condition"]=v["condition"]
            else:  # PluginValidation
                base["pluginId"]=v.get("pluginId","")
                if v.get("pluginInputs"): base["pluginInputs"]=[{"inputName":x["inputName"],"expression":x["expression"]} for x in v["pluginInputs"]]
                if v.get("pluginParams"): base["pluginParams"]=[{"paramName":x["paramName"],"value":x["value"]} for x in v["pluginParams"]]
                base["onErrorBehavior"]=v.get("onErrorBehavior","SKIP_RECORDS")
                base["numberOfRetry"]=v.get("numberOfRetry",0); base["threadPoolSize"]=v.get("threadPoolSize",1)
            _write(os.path.join(SRC,"entities",ename,"validations",f"{v['_name']}.{vtp}.seml"), base)

        for uk in e.get("uniqueKeys", []):
            _write(os.path.join(SRC,"entities",ename,"unique_keys",f"{uk['_name']}.UniqueKey.seml"), {
                "_package":f"{PKG}.entities.{ename}.unique_keys","_name":uk["_name"],"_type":"UniqueKey",
                "entity":f"{PKG}.entities.{ename}.{ename}","label":uk.get("label",uk["_name"]),
                "validationLabel":uk.get("validationLabel",uk.get("label",uk["_name"])),
                "validationScope":uk.get("validationScope","PRE_CONSO"),
                "keyAttributes":[{"attribute":f"{PKG}.entities.{ename}.{ename}.{a}"} for a in uk["attributes"]]})

    # ---------------- References ----------------
    for r in REFS:
        name = short(r["qualifiedName"]); to_role = r["toRoleName"]
        _write(os.path.join(SRC,"references",f"{name}.Reference.seml"), {
            "_package":f"{PKG}.references","_type":"Reference","label":r.get("label",name),"_name":name,
            "description":r.get("description","") or name,"documentation":r.get("description","") or name,
            "deletePropagation":r.get("deletePropagation","RESTRICT"),
            "fromEntity":r["fromEntity"],"fromRoleName":r["fromRoleName"],
            "fromRoleLabel":r.get("fromRoleLabel",r["fromRoleName"]),"fromRolePluralLabel":r.get("fromRolePluralLabel",r["fromRoleName"]),
            "physicalName":r.get("physicalName", name.upper()[:25]),
            "toEntity":r["toEntity"],"toRoleName":to_role,
            "toRolePhysicalName":r.get("toRolePhysicalName", to_role.upper()[:25]),"toRoleLabel":r.get("toRoleLabel",to_role),
            "validationScope":r.get("validationScope","PRE_CONSO"),
            "foreignAttribute":{"_type":"ForeignAttribute","_name":to_role,"entity":r["toEntity"],
                "label":r.get("toRoleLabel",to_role),"physicalName":r.get("toRolePhysicalName", to_role.upper()[:25]),"searchable":True}})

    # ---------------- per-entity UI ----------------
    def display_card(ename, e):
        atoms = e.get("atomicAttributes", []); prim=None
        # The primary text must be String-typed: a reference field falls back to the raw FK
        # code (text) when unmatched, and a numeric primary text produces a mixed-type CASE
        # (text vs bigint/decimal) that PostgreSQL rejects at render (BadSqlGrammarException).
        # entity attributes carry their type under `abstractAtomicType` (complex-type members use
        # `dataType`) — check both, else every attribute is wrongly treated as text and a numeric
        # attribute can be picked as primary text (mixed-type CASE crash on reference render).
        # A LOV-typed attribute (dataType = the LOVType QN) is stored as a STRING — col_datatype() maps it
        # to STRING — so it is a legitimate primary text (a type/category label often IS the best one).
        # Excluding it pushes the fallback onto the next free-text attribute, which is usually a poor
        # choice (a free-text note or an account number instead of the record's type).
        def is_text(a):
            dt = a.get("abstractAtomicType") or a.get("dataType","String")
            return is_lov(dt) or str(base_type(dt)).lower() in ("string","text")
        str_atoms = [a for a in atoms if is_text(a)]
        for a in str_atoms:
            n=short(a["qualifiedName"])
            if any(k in n for k in ("Nom","Libelle","Name","Desc")): prim=n; break
        if not prim and str_atoms: prim = short(str_atoms[0]["qualifiedName"])
        if not prim: prim = short(atoms[0]["qualifiedName"]) if atoms else short(e["pkAttributes"][0]["qualifiedName"])
        # explicit per-entity override (a SemQL text expression, e.g. "Name || ' [' || Code || ']'").
        # Must be text-typed end to end (see reference-render CASE note above). A dict adds the card's
        # other text lines: {"primary": expr, "secondary": expr, "supporting": expr} — COALESCE every
        # concatenation operand ('||' with a null yields null and blanks the whole line).
        sec_txt = sup_txt = None
        if ename in DISPLAY_TEXT:
            dt_cfg = DISPLAY_TEXT[ename]
            if isinstance(dt_cfg, dict):
                prim = dt_cfg.get("primary", prim)
                sec_txt = dt_cfg.get("secondary"); sup_txt = dt_cfg.get("supporting")
            else:
                prim = dt_cfg
        d = {"_package":f"{PKG}.entities.{ename}.display_cards","_type":"DisplayCard","_name":f"{ename}DisplayCard",
             "entity":f"{PKG}.entities.{ename}.{ename}","default":True,"primaryTextExpression":prim,
             "avatarImageValue":e.get("iconUrl","images://mdi/book.svg"),
             "primaryImageValueInterpreter":"LITERAL","avatarImageSourceType":"URL","primaryImageAlign":"MIDDLE_CENTER",
             "primaryImageMode":"FIT","primaryImageFallbackValueInterpreter":"LITERAL","primaryImageFallbackSourceType":"URL",
             "avatarImageValueInterpreter":"LITERAL","primaryImageSourceType":"URL","avatarImageAlign":"MIDDLE_CENTER","avatarImageMode":"FIT"}
        if sec_txt: d["secondaryTextExpression"]=sec_txt
        if sup_txt: d["supportingTextExpression"]=sup_txt
        # Avatar driven by a Binary attribute (logo / photo) instead of a static icon URL:
        # cfg["avatar_attribute"] = {entity: attr}. The three properties move together — value = the
        # attribute, interpreter = SEMQL, sourceType = CONTENT (the stored bytes). The avatar has NO
        # fallback field, so a record without an image simply shows no avatar.
        if ename in AVATAR_ATTR:
            d.update({"avatarImageValue":AVATAR_ATTR[ename],"avatarImageValueInterpreter":"SEMQL",
                      "avatarImageSourceType":"CONTENT"})
        # Dynamic avatar URL: SEMQL interpreter + URL source (vs CONTENT above, which reads bytes).
        if ename in AVATAR_URL_EXPR:
            d.update({"avatarImageValue":AVATAR_URL_EXPR[ename],"avatarImageValueInterpreter":"SEMQL",
                      "avatarImageSourceType":"URL"})
        # Grid (tile) mode renders the card's PRIMARY image, and the build rejects a grid-enabled
        # collection whose card defines none ("does not define a primary image value") — mirror the
        # avatar source (including a dynamic avatar_url_expr) with the entity icon as fallback.
        if ename in GRID_VIEWS:
            d["primaryImageValue"]=d["avatarImageValue"]
            d["primaryImageValueInterpreter"]=d["avatarImageValueInterpreter"]
            d["primaryImageSourceType"]=d["avatarImageSourceType"]
            d["primaryImageFallbackValue"]=e.get("iconUrl","images://mdi/book.svg")
        return d

    ID_COLUMNS = cfg.get("id_columns", [])          # entities whose collection shows the golden id (exportable)
    # Dynamic row coloring: cfg["row_colors"] = {entity: {"textColor": <SemQL returning a color or
    # null>, "cellBackgroundColor"?: <SemQL>}}. Applied to every column of the entity's collection view
    # (whole-row effect); a CASE with no ELSE returns null = the default color.
    ROW_COLORS = cfg.get("row_colors", {})
    GRID_VIEWS = cfg.get("grid_views", [])          # entities whose collection also offers grid (tile) mode
    LIST_AVATARS = bool(cfg.get("list_avatars", False))  # show the display-card avatar in list mode
    HIDDEN_COLUMNS = cfg.get("hidden_columns", {})  # {entity: [attrs]} -> visibleByDefault false (column picker keeps them)
    def collection_view(ename, e):
        cols=[]
        if ename in ID_COLUMNS:                     # golden-id column — visible & included in app exports
            _pk = short(e["pkAttributes"][0]["qualifiedName"])
            cols.append({"_type":"IdColumn","_name":"GoldenId","label":L("id_column"),"value":_pk,
                         "useCustomLabel":True,"dataType":col_datatype(e["pkAttributes"][0]["abstractAtomicType"]),
                         "columnAlign":"LEFT","visibleByDefault":True})
        for r in OUT_REFS.get(ename, []):
            tr=r["toRoleName"]
            cols.append({"_type":"ReferenceColumn","_name":tr,"value":f"FDN_{tr}","useCustomLabel":False,
                         "dataType":"STRING","columnAlign":"LEFT","visibleByDefault":True,"referencedEntity":r["toEntity"]})
        for a in e.get("atomicAttributes", []):
            n=short(a["qualifiedName"]); dt=a["abstractAtomicType"]
            # Binary attributes (logo, scanned document) have no sensible table column — the bytes are not
            # renderable as text and a STRING column over them is a display defect. They belong on the form
            # (ImageField / ObjectField) and, for an image, on the display-card avatar.
            if str(base_type(dt)) == "Binary": continue
            cols.append({"_type":column_type(dt),"_name":n,"value":n,"useCustomLabel":False,
                         "dataType":col_datatype(dt),"columnAlign":"LEFT",
                         "visibleByDefault":n not in HIDDEN_COLUMNS.get(ename, [])})
        rc = ROW_COLORS.get(ename)
        if rc:
            for c in cols:
                cp = c.setdefault("componentProperties", {})
                if rc.get("textColor"):
                    cp["textColor"]=rc["textColor"]; cp["textColorValueInterpreter"]="SEMQL"
                if rc.get("cellBackgroundColor"):
                    cp["cellBackgroundColor"]=rc["cellBackgroundColor"]; cp["cellBackgroundColorValueInterpreter"]="SEMQL"
        return {"_package":f"{PKG}.entities.{ename}.collection_views","_type":"CollectionView","_name":f"{ename}CollectionView",
                "entity":f"{PKG}.entities.{ename}.{ename}","default":True,
                "displayCard":f"{PKG}.entities.{ename}.display_cards.{ename}DisplayCard",
                "gridAllowed":ename in GRID_VIEWS,"gridColumns":4,"gridTextPosition":"BOTTOM","gridTileHeight":"1:1","gridTileLines":2,
                "listAllowed":True,"listItemLines":2 if LIST_AVATARS else 1,"listShowDisplayCardAvatar":LIST_AVATARS,"listShowDivider":True,
                "tableAllowed":True,"tableDisplayCardColumnLabel":e.get("label",ename),"tableRowLines":1,"tableShowDisplayCard":True,
                "tableColumns":cols}

    def make_field(name, dt, is_ref=False, ref_entity=None, is_id=False, widget=None):
        # `widget` is either a field-type string or a dict {"type": …, <other field properties>} —
        # see FIELD_WIDGETS. Never assign the dict to `_type` (unbuildable form).
        wdict = widget if isinstance(widget, dict) else {}
        ft = (wdict.get("type") if wdict else widget) or ("IdField" if is_id else field_type(dt, is_ref))
        f={"_type":ft,"_name":name,"value":name,"useCustomLabel":False,"dataType":col_datatype(dt)}
        if is_ref and ref_entity: f["referencedEntity"]=ref_entity
        for k,v in wdict.items():
            if k != "type": f[k]=v                 # dataType / label / componentProperties / …
        if f.get("label") and "useCustomLabel" not in wdict: f["useCustomLabel"]=True
        return f

    FORM_FIELD_QN = {}   # {ename: {fieldName: full form QN}} — filled by form(); used to wire fuzzy lookups
    def form(ename, e):
        pk=e["pkAttributes"][0]; pk_name=short(pk["qualifiedName"]); pk_mode=pk.get("idGenerationType","MANUAL")
        fields=[]
        if pk_mode=="MANUAL": fields.append(make_field(pk_name, pk["abstractAtomicType"], is_id=True))
        for r in OUT_REFS.get(ename, []):
            fields.append(make_field(f"FDN_{r['toRoleName']}", "String", is_ref=True, ref_entity=r["toEntity"]))
        widgets = FIELD_WIDGETS.get(ename, {})
        for a in e.get("atomicAttributes", []):
            an = short(a["qualifiedName"])
            fields.append(make_field(an, a["abstractAtomicType"], widget=widgets.get(an)))
        for cfd in COMPUTED_FIELDS.get(ename, []):
            cf={"_type":cfd.get("_type","MarkdownField"),"_name":cfd["_name"],"value":cfd["value"],
                "useCustomLabel":True,"label":cfd.get("label",cfd["_name"]),"dataType":cfd.get("dataType","STRING")}
            # an ObjectField computed field carries its rendering config (sourceType url/content, objectHeight)
            if cfd.get("componentProperties"): cf["componentProperties"]=cfd["componentProperties"]
            fields.append(cf)
        tab={"_type":"FormTab","_name":ename,"label":e.get("label",ename),"documentationInterpreter":"LITERAL",
             "visibleValue":"1","visibleValueInterpreter":"LITERAL","displayFormTabAs":"ICON_LABEL",
             "iconUrl":e.get("iconUrl","images://mdi/book.svg"),"labelWidth":"150"}
        fmap={f["_name"]:f for f in fields}
        def rows(prefix, flds):
            return [{"_type":"FormContainer","_name":f"{prefix}Row{j//3+1}","layoutDirection":"ROW","content":flds[j:j+3]}
                    for j in range(0,len(flds),3)]
        layout=FORM_LAYOUT.get(ename)
        if layout:
            used=set(); sections=[]
            for bn in FORM_BANNERS.get(ename, []):
                sections.append({"_type":"FormSection","_name":bn["_name"],"label":bn.get("label"," "),
                    "layoutDirection":"COLUMN",
                    "visibleValue":bn["visible"],"visibleValueInterpreter":"SEMQL",
                    "content":[{"_type":"MarkdownField","_name":f"{bn['_name']}Text","value":bn["text"],
                                "useCustomLabel":True,"label":" ","dataType":"STRING",
                                "authoringMode":"force-read-only"}]})
            for i,entry in enumerate(layout,1):
                lbl, names = entry[0], entry[1]
                sec_doc = entry[2] if len(entry) > 2 else None   # optional markdown documentation
                secfields=[fmap[n] for n in names if n in fmap]; used.update(names)
                if not secfields: continue
                sec={"_type":"FormSection","_name":f"Sec{i}","label":lbl,"layoutDirection":"COLUMN","content":rows(f"S{i}",secfields)}
                if sec_doc: sec["documentation"]=sec_doc; sec["documentationInterpreter"]="LITERAL"
                sections.append(sec)
            leftover=[f for f in fields if f["_name"] not in used]
            if leftover:
                sections.append({"_type":"FormSection","_name":"SecOther","label":L("form_section_other"),"layoutDirection":"COLUMN","content":rows("SA",leftover)})
            tab["content"]=[{"_type":"FormContainer","_name":"Main","layoutDirection":"COLUMN","content":sections}]
        elif len(fields)<=6:
            tab["content"]=fields
        else:
            sections=[{"_type":"FormSection","_name":f"Section{idx+1}","label":L("form_section_generic",n=idx+1),"layoutDirection":"COLUMN",
                       "content":rows(f"R{idx+1}",fields[i:i+4])} for idx,i in enumerate(range(0,len(fields),4))]
            tab["content"]=[{"_type":"FormContainer","_name":"Main","layoutDirection":"COLUMN","content":sections}]
        coll_tabs=[]
        for fc in FORM_COLLECTIONS.get(ename, []):
            tgt=short(fc["target"])
            collection_el={"_type":"FormCollection","_name":fc["_name"],"label":fc["label"],"useCustomLabel":True,
                "targetEntity":fc["target"],"transitionPath":fc["path"],
                "collection":f"{PKG}.entities.{tgt}.collection_views.{tgt}CollectionView",
                "actionSet":f"{PKG}.entities.{tgt}.action_sets.{tgt}ActionSet",
                "tableAllowed":True,"listAllowed":True,"gridAllowed":False,"displayRecordCount":"ALWAYS",
                "enableUserDefinedSort":True}
            coll_tabs.append({"_type":"FormTab","_name":f"{fc['_name']}Tab","label":fc["label"],
                "documentationInterpreter":"LITERAL","visibleValue":"1","visibleValueInterpreter":"LITERAL",
                "displayFormTabAs":"ICON_LABEL","iconUrl":fc.get("icon","images://mdi/table.svg"),"labelWidth":"150",
                "content":[collection_el]})
        # Record each form field's full QN (fuzzy-lookup referenceFormFieldConfigs need the field's qualified
        # name, not a short name — the build rejects a bare name with "Unknown reference"). Walk the tab tree.
        _fq={}
        def _walk_qn(node, prefix):
            for ch in node.get("content", []):
                qn=f"{prefix}.{ch['_name']}"
                if isinstance(ch, dict) and ch.get("content"): _walk_qn(ch, qn)
                else: _fq[ch["_name"]]=qn
        _walk_qn(tab, f"{PKG}.entities.{ename}.forms.{ename}Form.{ename}")
        FORM_FIELD_QN[ename]=_fq
        return {"_package":f"{PKG}.entities.{ename}.forms","_type":"Form","_name":f"{ename}Form",
                "entity":f"{PKG}.entities.{ename}.{ename}","default":True,"formTabs":[tab]+coll_tabs}

    def action_set(ename):
        st=f"{PKG}.entities.{ename}.steppers.Author{ename}"; fuzzy=ename in FUZZY
        import_rec="MASTER" if fuzzy else "GOLDEN"
        actions=[
            {"_type":"CreateAction","_name":"Create","label":L("act_create"),"useCustomLabel":True,"stepper":st,
             "createMultiple":False,"createdRecordType":"GOLDEN","waitDialogEnabled":False,"allowOtherPublishers":True},
            {"_type":"EditAction","_name":"Edit","label":L("act_edit"),"useCustomLabel":True,"stepper":st,
             "multipleSelectionAllowed":True,"availableForGoldenData":True,"availableForMasterData":False,
             "availableForErrorData":False,"waitDialogEnabled":False},
            {"_type":"MassUpdateAction","_name":"MassUpdate","label":L("act_mass_update"),"useCustomLabel":True,"stepper":st,
             "availableForGoldenData":True,"availableForErrorData":False,"availableForMasterData":False,"waitDialogEnabled":False},
            {"_type":"DeleteAction","_name":"Delete","label":L("act_delete"),"useCustomLabel":True,"multipleSelectionAllowed":True,
             "deleteType":"HARD_DELETE","waitDialogEnabled":False,"availableForGoldenData":True,"availableForMasterData":False},
            {"_type":"ExportAction","_name":"Export","label":L("act_export"),"useCustomLabel":True,"waitDialogEnabled":False},
            {"_type":"ImportAction","_name":"Import","label":L("act_import"),"useCustomLabel":True,"importMode":"CREATE_AND_UPDATE",
             "stepper":st,"importedRecordType":import_rec,"waitDialogEnabled":False,"allowOtherPublishers":True},
        ]
        if ename in WORKFLOW_ENTITIES:
            actions.append({"_type":"StartWorkflowEntityAction","_name":f"Submit{ename}ForValidation",
                "label":L("act_submit_validation"),"useCustomLabel":True,
                "startEvent":f"{PKG}.workflows.Validation{ename}.Start","waitDialogEnabled":False})
        for wa in WORKFLOW_ACTIONS.get(ename, []):
            actions.append({"_type":"StartWorkflowEntityAction","_name":wa["_name"],"label":wa["label"],"useCustomLabel":True,
                "startEvent":wa["startEvent"],"waitDialogEnabled":False})
        if fuzzy:
            dm=f"{PKG}.entities.{ename}.dups_managers.Manage{ename}Dups"
            actions += [
                {"_type":"DirectConfirmDupsAction","_name":"DirectConfirmDuplicates","label":L("act_direct_confirm"),"useCustomLabel":False,"waitDialogEnabled":False},
                {"_type":"ReviewAndConfirm","_name":"ReviewAndConfirm","label":L("act_review_confirm"),"useCustomLabel":True,"dupsManager":dm,"enableEdit":True,"mandateConfirmAll":False,"waitDialogEnabled":False},
                {"_type":"MergeOrSplit","_name":"MergeOrSplit","label":L("act_merge_split"),"useCustomLabel":True,"dupsManager":dm,"enableEdit":True,"waitDialogEnabled":False},
                {"_type":"ReviewSuggestions","_name":"ReviewSuggestions","label":L("act_review_sugg"),"useCustomLabel":True,"dupsManager":dm,"enableEdit":True,"waitDialogEnabled":False,"onAcceptPromptGoldenId":False,"mandateResolveAllSuggestions":False},
                {"_type":"ExplainRecordAction","_name":"ExplainRecord","label":L("act_explain_record"),"useCustomLabel":True,
                 "displayCard":f"{PKG}.entities.{ename}.display_cards.{ename}DisplayCard",
                 "formTab":f"{PKG}.entities.{ename}.forms.{ename}Form.{ename}","waitDialogEnabled":False},
            ]
        return {"_package":f"{PKG}.entities.{ename}.action_sets","_type":"ActionSet","_name":f"{ename}ActionSet",
                "entity":f"{PKG}.entities.{ename}.{ename}","label":L("action_set",entity=ename),"defaultActionSet":True,"actions":actions}

    # Composition (owned) children = CASCADE references, indexed by parent (toEntity); a child is the
    # "many" side (fromEntity). Self-hierarchies (fromEntity == toEntity) are indexed per entity. Pure
    # lookups (RESTRICT, e.g. SupplierHasCountry / SupplierHasLegalEntity) are NOT parent→child and are
    # deliberately excluded — they must never spawn a child-creation step.
    STEPPER_CHILDREN = cfg.get("stepper_children", False)
    _IN_CASCADE = {}; _SELF_REF = {}; _SELF_ROLES = {}
    for _r in REFS:
        _fe, _te = short(_r["fromEntity"]), short(_r["toEntity"])
        if _fe == _te:
            _SELF_REF[_fe] = short(_r["qualifiedName"])
            _SELF_ROLES[_fe] = (_r["fromRoleName"], _r["toRoleName"])  # (downward path role, parent role)
        elif _r.get("deletePropagation") == "CASCADE":
            _IN_CASCADE.setdefault(_te, []).append((_fe, short(_r["qualifiedName"])))

    def _form_wiring(ename):
        # Enrichers/validations wired into a FormStep (see stepper trigger policy below). Reused for the
        # root form step and every descendant form step.
        e = ENT.get(ename, {}); fe=[]; fv=[]
        for en in e.get("enrichers", []):
            enn = short(en["qualifiedName"]) if "qualifiedName" in en else en["_name"]
            trig = en.get("stepTrigger")
            if trig is None:
                trig = {"executedOnDataChange":True} if en.get("_type","SemQLEnricher")=="SemQLEnricher" else {"executedOnButtonClick":True}
            if trig == {} or trig is False: continue
            fe.append({"enricher":f"{PKG}.entities.{ename}.enrichers.{enn}", **trig})
        for v in e.get("validations", []):
            trig = v.get("stepTrigger")
            if trig is None: trig = {"executedOnDataChange":True,"executedOnFormOpen":True}
            if trig == {} or trig is False: continue
            fv.append({"validationType":"CHECK" if v.get("_type","SemQLValidation")=="SemQLValidation" else "PLUGIN",
                       "validator":f"{PKG}.entities.{ename}.validations.{v['_name']}", **trig})
        return fe, fv

    # Fuzzy lookup rules must be WIRED to a reference field IN THE STEPPER to surface at runtime (they are
    # NOT automatic on the browse view). Each cfg["fuzzy_lookups"] entry becomes a referenceFormFieldConfig
    # on the entity's form step: {fdnFormField: FDN_<toRole>, fuzzyLookup: {rule, minScore}}.
    def _ref_of(ref_qn):
        return next((x for x in REFS if x["qualifiedName"] == ref_qn), None)
    def _ref_target(ref_qn):                       # the reference's TARGET entity (short name)
        r = _ref_of(ref_qn); return short(r["toEntity"]) if r else None
    def _ref_role(ref_qn):                         # the reference's toRoleName (= the FDN_ form-field suffix)
        r = _ref_of(ref_qn); return r["toRoleName"] if r else None
    FUZZY_FORM = {}
    for fl in cfg.get("fuzzy_lookups", []):
        tgt = _ref_target(fl["reference"]) or fl["entity"]
        role = _ref_role(fl["reference"]) or fl["_name"]
        # bare field name (default = the generated FDN_<toRole> reference field); resolved to its full form
        # QN in _form_step (the build rejects a short name). Pass fl["fdnField"] to override.
        cfgf = {"fdnFormField": fl.get("fdnField", f"FDN_{role}"),
                "referencePickerType": fl.get("pickerType", "AUTO_COMPLETE"), "enableUserSort": True,
                "fuzzyLookup": {"rule": f"{PKG}.entities.{fl['entity']}.fuzzy_lookup_rules.{fl['_name']}",
                                "minScore": fl.get("minScore", 0)}}
        # referenceFilter = hard filter on the records the picker DISPLAYS (same Record/Referenced context as
        # the lookup). Needed because an AUTO_COMPLETE picker otherwise searches the whole reference set —
        # the binningCondition only bounds the fuzzy scoring, not the browsable list.
        if fl.get("referenceFilter"): cfgf["referenceFilter"] = fl["referenceFilter"]
        # A COLLECTION picker REQUIRES a collection view (runtime NPE otherwise) — a focused one built from
        # pickerColumns on the TARGET entity, else the target's default collection view.
        if cfgf["referencePickerType"] == "COLLECTION":
            _pv = fl.get("pickerView", f"{fl['_name']}PickerView") if fl.get("pickerColumns") else f"{tgt}CollectionView"
            cfgf["referencePickerCollectionView"] = f"{PKG}.entities.{tgt}.collection_views.{_pv}"
        FUZZY_FORM.setdefault(fl["entity"], []).append(cfgf)
    def _form_step(step_name, ename):
        e = ENT.get(ename, {}); fe, fv = _form_wiring(ename)
        d = {"_type":"FormStep","_name":step_name,"label":e.get("label",ename),
             "canFinishSubLevel":True,"enabledOnParentCreate":True,"enabledOnParentEdit":True,"formFieldsMode":"AUTO",
             "enableMasterValuePicking":False,"formTab":f"{PKG}.entities.{ename}.forms.{ename}Form.{ename}"}
        if fe: d["formStepEnrichers"]=fe
        if fv: d["formStepValidations"]=fv
        if ename in FUZZY_FORM:
            qmap = FORM_FIELD_QN.get(ename, {})       # resolve each bare fdnFormField to its full form QN
            d["referenceFormFieldConfigs"]=[{**c, "fdnFormField": qmap.get(c["fdnFormField"], c["fdnFormField"])}
                                            for c in FUZZY_FORM[ename]]
        return d

    def _uniq(base, used):
        n=base; i=2
        while n in used: n=f"{base}{i}"; i+=1
        used.add(n); return n

    def _child_coll(ename, ref_qn, used, depth, self_done, is_self):
        # A child CollectionStep. NB: a FormStep cannot hold childSteps — sub-collections
        # (grandchildren) are SIBLINGS of the form step inside this collection's childSteps.
        e = ENT.get(ename, {}); prefix = "Child" if is_self else ""
        _hl = HIERARCHY_LABELS.get(ename, {}) if is_self else {}
        coll_name=_uniq(_hl.get("stepName", f"{prefix}{ename}Collection"), used)
        form_name=_uniq(f"{prefix}{ename}", used)
        steps=[_form_step(form_name, ename)] + _child_colls(ename, used, depth+1, self_done)
        return {"_type":"CollectionStep","_name":coll_name,
                "label":_hl.get("plural", _hl.get("label", e.get("pluralLabel",f"{ename}s"))),
                "oneToManyReference":f"{PKG}.references.{ref_qn}",
                "canFinishSubLevel":True,"childDeleteType":"HARD_DELETE","childImportModeOnParentEdit":"CREATE_AND_UPDATE",
                "createChildUsingManyToManyPicker":False,"customSortEnabled":False,"userDefinedSortEnabled":True,
                "defaultDisplayType":"TABLE","displayGridAllowed":False,"displayListAllowed":True,"displayTableAllowed":True,
                "enabledOnParentCreate":True,"enabledOnParentEdit":True,
                "enableChildCreationOnParentCreate":True,"enableChildCreationOnParentEdit":True,
                "enableChildEditOnParentCreate":True,"enableChildEditOnParentEdit":True,"enableChildDeleteOnParentEdit":True,
                "enableChildCopyOnParentCreate":False,"enableChildCopyOnParentEdit":False,
                "enableChildImportOnParentCreate":False,"enableChildImportOnParentEdit":False,
                "enableChildRemoveOnParentCreate":False,"enableChildRemoveOnParentEdit":False,
                "skipToChildCreationOnParentCreate":False,"skipToChildEditingOnParentEdit":False,
                "manyToManyCustomSortEnabled":False,"manyToManyUserDefinedSortEnabled":False,"manyToManyDefaultDisplayType":"TABLE",
                "manyToManyDisplayGridAllowed":False,"manyToManyDisplayListAllowed":False,"manyToManyDisplayTableAllowed":False,
                "formFieldsMode":"AUTO","linear":False,"useCustomCollectionLabel":False,
                "collectionView":f"{PKG}.entities.{ename}.collection_views.{ename}CollectionView",
                "displayCard":f"{PKG}.entities.{ename}.display_cards.{ename}DisplayCard","childSteps":steps}

    def _child_colls(parent_ent, used, depth, self_done):
        if depth > 3: return []   # cap the descendant depth (root=0)
        out=[]
        for (child_ent, ref_qn) in _IN_CASCADE.get(parent_ent, []):
            out.append(_child_coll(child_ent, ref_qn, used, depth, set(self_done), False))
        sr = _SELF_REF.get(parent_ent)
        if sr and parent_ent not in self_done:            # self-hierarchy, expanded once per branch
            out.append(_child_coll(parent_ent, sr, used, depth, set(self_done)|{parent_ent}, True))
        return out

    def stepper(ename, e):
        # Root form step always carries the entity's enricher/validation wiring. When
        # cfg["stepper_children"] is on, a CORE (business) entity's stepper is completed with its
        # descendant tree (owned CASCADE children + self-hierarchy), recursively. Reference entities
        # and pure lookups get no child steps.
        used = {f"{ename}Collection", ename}
        root_children = [_form_step(ename, ename)]
        if STEPPER_CHILDREN and ename in CORE:
            root_children += _child_colls(ename, used, 1, set())
        return {"_package":f"{PKG}.entities.{ename}.steppers","_type":"Stepper","_name":f"Author{ename}",
                "entity":f"{PKG}.entities.{ename}.{ename}","label":e.get("pluralLabel",ename),
                "rootStep":{"_type":"CollectionStep","_name":f"{ename}Collection","label":e.get("pluralLabel",ename),
                    "canFinishSubLevel":True,"enabledOnParentCreate":True,"enabledOnParentEdit":True,"formFieldsMode":"AUTO",
                    "linear":False,"childDeleteType":"HARD_DELETE",
                    "collectionView":f"{PKG}.entities.{ename}.collection_views.{ename}CollectionView",
                    "defaultDisplayType":"TABLE","customSortEnabled":False,"userDefinedSortEnabled":True,
                    "displayGridAllowed":False,"displayListAllowed":True,"displayTableAllowed":True,"useCustomCollectionLabel":False,
                    "childSteps":root_children}}

    BV_TRANSITIONS = cfg.get("bv_transitions", {})
    BV_FILTERS = cfg.get("bv_filters", {})
    # Record-lineage & history navigation (fuzzy entities): golden->master (MasterRecords) with
    # master->source (SourceRecords) nested; history transitions (MasterHistoryRecords / GoldenHistoryRecords)
    # added automatically when the entity is historized. Reserved transitionPaths; each renders a detail tab.
    # cfg["lineage_views"] = [entity names]; cfg["lineage_labels"] = {ename: {transitionName: label}} to override.
    LINEAGE_VIEWS = cfg.get("lineage_views", [])
    LINEAGE_LABELS = cfg.get("lineage_labels", {})
    def _lineage_bve(bvename, ent, nested=None):
        d={"_type":"BusinessViewEntity","_name":bvename,"entity":f"{PKG}.entities.{ent}.{ent}",
           "collection":f"{PKG}.entities.{ent}.collection_views.{ent}CollectionView",
           "form":f"{PKG}.entities.{ent}.forms.{ent}Form","displayCard":f"{PKG}.entities.{ent}.display_cards.{ent}DisplayCard",
           "displayRecordCount":"ALWAYS","enableUserDefinedSort":True,"outlineVisible":False,"overrideDefaultSort":False,
           "listAllowed":True,"tableAllowed":True,"gridAllowed":False,
           "businessEntitySearchConfigs":[{"_name":"TextConfig","_type":"BusinessEntitySearchTypeConfig","searchType":"TEXT"}]}
        if nested: d["transitions"]=nested
        return d
    def _lineage_block(ename, e):
        """The record-lineage / history transitions of a matching entity, or [] if it has none.

        Applies to FUZZY_MATCHED **and** ID_MATCHED: both have master and source records (only the match
        metadata — confidence, suggested merges — is fuzzy-specific). The history transitions require the
        data to be historized, so they follow the entity's historizeMaster / historizeGolden flags.
        Emitted on every business view of the entity, the standard one and the matching-review one.
        """
        if ename not in LINEAGE_VIEWS or e.get("entityType") not in ("FUZZY_MATCHED","ID_MATCHED"):
            return []
        lbl = LINEAGE_LABELS.get(ename, {}); out=[]
        nested = [_lineage_tr("SourceRecords","SourceRecords",lbl.get("SourceRecords","Source data"),
                      "images://mdi/database-arrow-right.svg",ename,f"{ename}Source")]
        if e.get("historizeMaster"):
            nested.append(_lineage_tr("MasterHistory","MasterHistoryRecords",lbl.get("MasterHistory","Source history"),
                      "images://mdi/history.svg",ename,f"{ename}MasterHist"))
        out.append(_lineage_tr("MasterRecords","MasterRecords",lbl.get("MasterRecords","Contributing sources"),
                      "images://mdi/puzzle.svg",ename,f"{ename}Master",nested))
        if e.get("historizeGolden"):
            out.append(_lineage_tr("GoldenHistory","GoldenHistoryRecords",lbl.get("GoldenHistory","Change history"),
                      "images://mdi/history.svg",ename,f"{ename}GoldenHist"))
        return out

    def _lineage_tr(name, path, label, icon, ent, bvename, nested=None):
        return {"_type":"BusinessViewTransition","_name":name,"transitionType":"FULLY_QUALIFIED","transitionPath":path,
                "useCustomLabel":True,"label":label,"pluralLabel":label,"displayFormTabAs":"ICON_LABEL",
                "displayTransitionNodeAs":"ICON_LABEL","iconUrl":icon,"filter":"1 = 1",
                "businessViewEntity":_lineage_bve(bvename, ent, nested)}
    # Named built-in filters powering the "Matching review" folder (referenced by BrowseBusinessViewAction.
    # appliedFilter). Boolean-flag trap: filter suggestions via `SuggestedMergeID IS NOT NULL` — never
    # `HasSuggestedMerge = 1` (builds, then fails at runtime) nor `= true` (SemQL has no boolean literal);
    # filter suspects via the STRING ConfirmationStatus. Both build- and runtime-validated.
    def _review_filters():
        return [
            {"_type":"BusinessEntityBuiltInFilter","_name":"SuggestedMerges","label":L("filter_suggested"),
             "description":L("filter_suggested_desc"),
             "semQlCondition":"SuggestedMergeID IS NOT NULL","visible":True},
            {"_type":"BusinessEntityBuiltInFilter","_name":"SuspectDuplicates","label":L("filter_suspect"),
             "description":L("filter_suspect_desc"),
             "semQlCondition":"MastersCount > 1 and ConfirmationStatus = 'PARTIALLY_CONFIRMED'","visible":True}]

    def _bv_entity(tname, tent):
        return {"_type":"BusinessViewEntity","_name":tname,"entity":tent,
                "actionSet":f"{PKG}.entities.{short(tent)}.action_sets.{short(tent)}ActionSet",
                "collection":f"{PKG}.entities.{short(tent)}.collection_views.{short(tent)}CollectionView",
                "form":f"{PKG}.entities.{short(tent)}.forms.{short(tent)}Form",
                "displayCard":f"{PKG}.entities.{short(tent)}.display_cards.{short(tent)}DisplayCard",
                "outlineVisible":False,"displayRecordCount":"ALWAYS",
                "businessEntitySearchConfigs":[{"_name":"TextConfig","_type":"BusinessEntitySearchTypeConfig","searchType":"TEXT"}],
                "overrideDefaultSort":False,"enableUserDefinedSort":True,"listAllowed":True,"tableAllowed":True,"gridAllowed":False}
    def business_view(ename, e):
        rbve={"_type":"BusinessViewEntity","_name":ename,"entity":f"{PKG}.entities.{ename}.{ename}",
              "actionSet":f"{PKG}.entities.{ename}.action_sets.{ename}ActionSet",
              "collection":f"{PKG}.entities.{ename}.collection_views.{ename}CollectionView",
              "form":f"{PKG}.entities.{ename}.forms.{ename}Form","outlineVisible":False,"displayRecordCount":"ALWAYS",
              "displayCard":f"{PKG}.entities.{ename}.display_cards.{ename}DisplayCard",
              "businessEntitySearchConfigs":[
                  {"_name":"TextConfig","_type":"BusinessEntitySearchTypeConfig","searchType":"TEXT"},
                  {"_name":"FormConfig","_type":"BusinessEntitySearchTypeConfig","searchType":"BY_FORM"},
                  {"_name":"AdvancedConfig","_type":"BusinessEntitySearchTypeConfig","searchType":"ADVANCED"},
                  {"_name":"SemqlConfig","_type":"BusinessEntitySearchTypeConfig","searchType":"SEMQL"}],
              "overrideDefaultSort":False,"enableUserDefinedSort":True,"listAllowed":True,"tableAllowed":True,"gridAllowed":True}
        # Named built-in filters powering the data-stewardship "Matching review" folder (referenced by
        # BrowseBusinessViewAction.appliedFilter). Only meaningful on a fuzzy entity (native match metadata).
        # Boolean-flag trap: filter suggestions via SuggestedMergeID IS NOT NULL (never HasSuggestedMerge = 1),
        # suspects via the string ConfirmationStatus (both build- & runtime-validated).
        if ename in MATCHING_REVIEW and e.get("entityType") == "FUZZY_MATCHED" and REVIEW_MODE != "DEDICATED":
            rbve["businessEntityBuiltInFilters"]=_review_filters()
        # Named, user-visible built-in filters on the entity's STANDARD view — cfg["bv_filters"] =
        # {entity: [{_name, label, condition, description?}]}. Each is offered in the view's filter
        # picker AND is referencable by a filtered nav action (appliedFilter must be a REFERENCE to a
        # named filter, QN <BV>.<rootBve>.<name> — an inline SemQL string is rejected by the build).
        if ename in BV_FILTERS:
            rbve.setdefault("businessEntityBuiltInFilters", [])
            rbve["businessEntityBuiltInFilters"] += [
                {"_type":"BusinessEntityBuiltInFilter","_name":f["_name"],"label":f["label"],
                 "description":f.get("description", f["label"]),
                 "semQlCondition":f["condition"],"visible":True} for f in BV_FILTERS[ename]]
        transitions=[]
        for t in (BV_TRANSITIONS.get(ename) or []):
            tr={"_type":"BusinessViewTransition","_name":t["_name"],"label":t["label"],"useCustomLabel":True,
                "transitionPath":t["path"],"transitionType":t.get("type","EMBEDDED_COLLECTION"),
                "businessViewEntity":_bv_entity(t["_name"]+"Ent", t["target"])}
            # EVERY transition renders a detail tab, and `displayFormTabAs` has no "hidden" value. A transition
            # whose child has no matching form tab therefore shows as a BLANK tab unless it carries
            # displayFormTabAs + iconUrl + pluralLabel (the tab label comes from pluralLabel, not label).
            # One that duplicates a form-collection tab is absorbed and can stay bare. Per-transition keys:
            # tab: True|False (or the individual properties) — see CLAUDE.md § Record-lineage & history.
            if t.get("tab"):                       # shorthand: the child has NO form tab of its own
                tr["pluralLabel"]=t.get("plural", t["label"])
                tr["displayFormTabAs"]="ICON_LABEL"
                tr["displayTransitionNodeAs"]="ICON_LABEL"
                tr["iconUrl"]=ENT.get(short(t["target"]),{}).get("iconUrl","images://mdi/table.svg")
                tr["visibleInFormTabCondition"]=f"any {t['path']} has (1=1)"
            # Any other BusinessViewTransition property can be passed straight through (hierarchy flags,
            # transitionVisible, nested `transitions`, …); explicit values always win over the shorthand.
            _CFG_ONLY = {"_name","label","path","type","target","tab","plural","icon"}
            for k, v in t.items():
                if k not in _CFG_ONLY and v is not None: tr[k]=v
            transitions.append(tr)
        # A hierarchy view needs the downward self-reference branch as a transition, otherwise the tree
        # shows no child level (enabling enableHierarchyView alone is NOT enough). Auto-add it (+ rootFilter
        # limiting roots to top nodes) for a self-referencing entity flagged as a hierarchy view.
        is_hier = ename in HIERARCHY_VIEWS
        root_filter = None
        if is_hier and ename in _SELF_ROLES:
            down_role, parent_role = _SELF_ROLES[ename]
            if not any(tr["transitionPath"] == down_role for tr in transitions):
                # cfg["hierarchy_labels"] = {entity: {"name":…, "label":…, "icon":…}} — the generic
                # "<Entity> children" is rarely the business word ("Sub-categories", "Subsidiaries").
                _hl = HIERARCHY_LABELS.get(ename, {})
                _hlbl = _hl.get("label", L("hierarchy_children",entity=ename))
                transitions.append({"_type":"BusinessViewTransition","_name":_hl.get("name",f"{ename}Children"),
                    "label":_hlbl,"pluralLabel":_hl.get("plural",_hlbl),"useCustomLabel":True,
                    # a transition tab with no iconUrl renders a blank icon slot next to its label
                    "iconUrl":_hl.get("icon", e.get("iconUrl","images://mdi/file-tree.svg")),
                    "transitionPath":down_role,"transitionType":"FULLY_QUALIFIED",
                    # also expose the hierarchy transition as a tab in the record detail (business view).
                    # pluralLabel gives the tab its label; visibleInFormTabCondition hides the tab when the
                    # record has no children (both needed — displayFormTabAs alone shows an empty, unlabelled tab).
                    "displayFormTabAs":"ICON_LABEL","displayTransitionNodeAs":"ICON_LABEL",
                    "visibleInFormTabCondition":f"any {down_role} has (1=1)",
                    # make the transition actually appear in the hierarchy tree (checkbox = SemQL "has children");
                    # transitionVisible '0' hides the grouping node so children sit directly under the parent.
                    "enableHierarchy":f"any {down_role} has (1=1)","enableHierarchyInterpreter":"SEMQL",
                    "expandHierarchyByDefault":True,"transitionVisible":"0","transitionVisibleInterpreter":"LITERAL",
                    # reference the ROOT business-view entity itself -> covers unlimited recursion depth
                    # without duplicating the level definition (accelerator pattern).
                    "businessViewEntity":{"_type":"BusinessViewEntityReference",
                        "ref":f"{PKG}.entities.{ename}.business_views.{ename}BusinessView.{ename}"}})
            pk_name = short(e["pkAttributes"][0]["qualifiedName"])
            root_filter = f"{parent_role}.{pk_name} IS NULL"
        # Record-lineage & history transitions for a fuzzy entity opted into cfg["lineage_views"].
        transitions += _lineage_block(ename, e)
        if transitions:
            rbve["transitions"]=transitions
        bv={"_package":f"{PKG}.entities.{ename}.business_views","_type":"BusinessView","_name":f"{ename}BusinessView",
            "entity":f"{PKG}.entities.{ename}.{ename}","rootLabel":e.get("pluralLabel",ename),
            "rootPluralLabel":e.get("pluralLabel",ename),"displayRootNodeAs":"ICON_LABEL","label":e.get("label",ename),
            "rootBusinessViewEntity":rbve}
        # A hierarchy source is a self-reference (auto-wired above) OR any cross-entity transition
        # flagged with enableHierarchy through cfg["bv_transitions"] pass-through keys (e.g. a
        # Category -> SubType backbone, an assembly -> component BOM). cfg["hierarchy_views"] accepts
        # a list (open the tree by default when a hierarchy source exists) or a dict
        # {entity: {"open": bool, "root_filter": <SemQL>}} for per-entity control.
        _hier_cfg = HIERARCHY_VIEWS.get(ename, {}) if isinstance(HIERARCHY_VIEWS, dict) else {}
        if is_hier and _hier_cfg.get("root_filter"): root_filter = _hier_cfg["root_filter"]
        _has_tree = ename in _SELF_ROLES or any(tr.get("enableHierarchy") for tr in transitions)
        if root_filter: bv["rootFilter"]=root_filter
        bv["enableHierarchyView"]=is_hier
        bv["useHierarchyOnOpen"]=is_hier and bool(_hier_cfg.get("open", _has_tree))
        return bv

    # Pre-pass: lay out every form first so FORM_FIELD_QN is complete before any stepper wires a fuzzy
    # lookup (a form step can reference a fuzzy field on another entity via a child step). form() is pure.
    if cfg.get("fuzzy_lookups"):
        for _en, _e in ENT.items(): form(_en, _e)
    for ename, e in ENT.items():
        _write(os.path.join(SRC,"entities",ename,"display_cards",f"{ename}DisplayCard.DisplayCard.seml"), display_card(ename,e))
        _write(os.path.join(SRC,"entities",ename,"collection_views",f"{ename}CollectionView.CollectionView.seml"), collection_view(ename,e))
        _write(os.path.join(SRC,"entities",ename,"forms",f"{ename}Form.Form.seml"), form(ename,e))
        _write(os.path.join(SRC,"entities",ename,"action_sets",f"{ename}ActionSet.ActionSet.seml"), action_set(ename))
        _write(os.path.join(SRC,"entities",ename,"steppers",f"Author{ename}.Stepper.seml"), stepper(ename,e))
        _write(os.path.join(SRC,"entities",ename,"business_views",f"{ename}BusinessView.BusinessView.seml"), business_view(ename,e))

    # ---------------- Dedicated matching-review view (app.matching_review_view = "DEDICATED") ----------------
    # A stewardship collection that SHOWS the native match metadata as columns, under its own business view
    # carrying the review filters. The steward can then weigh a merge (confidence, number of masters,
    # confirmation status) instead of merely listing suspects on the standard golden collection.
    # Constraints honoured: these built-ins are rejected in `sortExpression`, `MatchGroupID` is NOT available
    # in a golden (GD) view, and `HasSuggestedMerge` / `IsConfirmed` are physically boolean — so the columns
    # use `SuggestedMergeID` and the string `ConfirmationStatus`, never a boolean comparison.
    _REVIEW_COLS = [("ConfidenceScore","Confidence score","DECIMAL","RIGHT"),
                    ("MastersCount","Contributing sources","INTEGER","RIGHT"),
                    ("ConfirmationStatus","Confirmation status","STRING","LEFT"),
                    ("SuggestedMergeID","Suggested merge","STRING","LEFT"),
                    ("SuggestedMergeMastersCount","Sources in the suggestion","INTEGER","RIGHT")]
    if REVIEW_MODE == "DEDICATED":
        for en in MATCHING_REVIEW:
            e = ENT.get(en, {})
            if e.get("entityType") != "FUZZY_MATCHED": continue
            cols=[{"_type":"TextColumn","_name":c,"value":c,"useCustomLabel":True,"label":lbl,
                   "dataType":dt,"columnAlign":al,"visibleByDefault":True} for c,lbl,dt,al in _REVIEW_COLS]
            # plus the entity's own display text, so a row is identifiable
            cols.append({"_type":"TextColumn","_name":"Record","value":display_card(en,e)["primaryTextExpression"],
                         "useCustomLabel":True,"label":e.get("label",en),"dataType":"STRING",
                         "columnAlign":"LEFT","visibleByDefault":True})
            _write(os.path.join(SRC,"entities",en,"collection_views",f"{en}StewardshipCollectionView.CollectionView.seml"), {
                "_package":f"{PKG}.entities.{en}.collection_views","_type":"CollectionView",
                "_name":f"{en}StewardshipCollectionView","entity":f"{PKG}.entities.{en}.{en}","default":False,
                "displayCard":f"{PKG}.entities.{en}.display_cards.{en}DisplayCard",
                "gridAllowed":False,"listAllowed":False,"tableAllowed":True,
                "tableDisplayCardColumnLabel":e.get("label",en),"tableRowLines":1,"tableShowDisplayCard":True,
                "tableColumns":cols})
            _write(os.path.join(SRC,"entities",en,"business_views",f"{en}MatchingReviewBusinessView.BusinessView.seml"), {
                "_package":f"{PKG}.entities.{en}.business_views","_type":"BusinessView",
                "_name":f"{en}MatchingReviewBusinessView","entity":f"{PKG}.entities.{en}.{en}",
                "rootLabel":L("nav_suspect",plural=e.get("pluralLabel",en)),
                "rootPluralLabel":L("nav_suspect",plural=e.get("pluralLabel",en)),
                "displayRootNodeAs":"ICON_LABEL","label":L("app_matching_review"),
                "description":L("nav_suspect_desc",plural=e.get("pluralLabel",en)),
                # both are MANDATORY on a BusinessView (schema) — omitting them fails the build with
                # 'Missing property "enableHierarchyView" / "useHierarchyOnOpen"'
                "enableHierarchyView":False,"useHierarchyOnOpen":False,
                "rootBusinessViewEntity":{
                    "_type":"BusinessViewEntity","_name":en,"entity":f"{PKG}.entities.{en}.{en}",
                    "actionSet":f"{PKG}.entities.{en}.action_sets.{en}ActionSet",
                    "collection":f"{PKG}.entities.{en}.collection_views.{en}StewardshipCollectionView",
                    "form":f"{PKG}.entities.{en}.forms.{en}Form",
                    "displayCard":f"{PKG}.entities.{en}.display_cards.{en}DisplayCard",
                    "outlineVisible":False,"displayRecordCount":"ALWAYS",
                    "businessEntityBuiltInFilters":_review_filters(),
                    **({"transitions":_lineage_block(en, e)} if en in LINEAGE_VIEWS else {}),
                    "businessEntitySearchConfigs":[
                        {"_name":"TextConfig","_type":"BusinessEntitySearchTypeConfig","searchType":"TEXT"},
                        {"_name":"SemqlConfig","_type":"BusinessEntitySearchTypeConfig","searchType":"SEMQL"}],
                    "overrideDefaultSort":False,"enableUserDefinedSort":True,
                    "listAllowed":False,"tableAllowed":True,"gridAllowed":False}})

    # ---------------- Model diagram ----------------
    diag = cfg.get("diagram", {})
    # Naive grid with generous spacing. NB: EntityShape auto-size is NOT uniform — height grows
    # with attribute count and width with the longest attribute label — so a regular grid will
    # overlap for tall/wide entities. This is a starting point only: tune positions by hand per the
    # size-aware layout guidance (isolate tall hub entities, cluster real neighbours, keep loosely
    # connected entities out of the link crossfire). See dxp-model-development-prompt.md.
    shapes=[]; cols=4; col_gap=520; row_gap=520
    for i,en in enumerate(allents):
        shapes.append({"_type":"EntityShape","_name":en,"entity":f"{PKG}.entities.{en}.{en}",
                       "borderColor":COLORS.get(en,"#455a64"),"fontTitleColor":"","height":-1,
                       "position":{"x":-600+(i%cols)*col_gap,"y":-400+(i//cols)*row_gap},"width":-1})
    # A referenceLink carries only `reference` (+ optional bendPoints); endpoints are resolved from
    # the reference's fromEntity/toEntity. `fromEntityShape`/`toEntityShape` are obsolete — do not emit.
    links=[{"bendPoints":[],
            "reference":f"{PKG}.references.{short(r['qualifiedName'])}"} for r in REFS]
    _write(os.path.join(SRC,"model_diagrams","MasterEntities.ModelDiagram.seml"), {
        "_package":f"{PKG}.model_diagrams","_type":"ModelDiagram","_name":"MasterEntities",
        "label":diag.get("label",L("diagram_label")),"description":diag.get("description",L("diagram_desc")),
        "attributeNameFormat":"LABEL","entityNameFormat":"LABEL","referenceRoleNameFormat":"LABEL","referenceNameFormat":"LABEL",
        "showAttributeDataType":False,"showForeignAttribute":True,"showInheritLinkName":False,"showInheritedAttributes":True,
        "showReferenceCardinality":True,"showReferenceName":False,"showReferenceRoles":True,
        "entityShapes":shapes,"referenceLinks":links})

    # ---------------- Application ----------------
    def browse(name, ename, label, icon, color):
        # `image` = folder-tile picture, `icon` = navigation-drawer glyph. Both must be set: with only
        # `image`, the drawer falls back to a generic colored folder icon (runtime-observed).
        return {"_type":"BrowseBusinessViewAction","_name":name,
                "businessView":f"{PKG}.entities.{ename}.business_views.{ename}BusinessView","label":label,
                "imageAlign":"MIDDLE_CENTER","imageMode":"FIT","nbRecordsBadgeVisible":False,
                "description":APP.get("browse_desc_prefix",L("app_browse_prefix"))+f" {label}",
                "image":icon,"icon":icon,"iconColor":color}
    def import_action(ename):
        return {"_type":"ImportDataAppAction","_name":f"Import{ename}","label":f"{APP.get('import_label',L('app_import_label'))} {ename}",
                "image":"images://default/folder-item-import.png","imageAlign":"MIDDLE_CENTER","imageMode":"FIT",
                "icon":ENT[ename].get("iconUrl","images://mdi/book.svg"),
                "importAction":f"{PKG}.entities.{ename}.action_sets.{ename}ActionSet.Import"}
    app_name=APP.get("name", PKG)
    cg=APP.get("core_group",{}); rg=APP.get("ref_group",{})
    # Top-level browse tiles. Defaults to CORE, but `app["browsers"]` narrows it: an entity can belong to
    # CORE (global search, ingest job, stepper children) while NOT deserving its own entry point — a contact
    # or a bank account is reached through its parent, not browsed on its own.
    APP_BROWSERS = APP.get("browsers", CORE)
    NAV_LABELS = APP.get("nav_labels_visible", False)   # show the nav-group labels in the drawer
    core_browsers=[browse(f"Browse{en}",en,ENT[en].get("pluralLabel",en),ENT[en].get("iconUrl","images://mdi/book.svg"),cg.get("color","md:blue")) for en in APP_BROWSERS]
    # Sub-folders of the master-data folder, to group the entities that are NOT top-level entry points:
    # app["browser_folders"] = [{_name, label, icon?, color?, entities:[…]}]. Keeps the drawer readable
    # (three real hubs at the top, their satellites one level down) without dropping any browse action.
    for _bf in APP.get("browser_folders", []):
        _col = _bf.get("color","md:indigo")
        core_browsers.append({"_type":"FolderAction","_name":_bf["_name"],"imageAlign":"MIDDLE_CENTER",
            "imageMode":"FIT","label":_bf.get("label",_bf["_name"]),
            "image":_bf.get("icon","images://mdi/folder.svg"),"icon":_bf.get("icon","images://mdi/folder.svg"),"iconColor":_col,
            "appActions":[browse(f"Browse{en}",en,ENT[en].get("pluralLabel",en),
                                 ENT[en].get("iconUrl","images://mdi/book.svg"),_col) for en in _bf["entities"]]})
    # Folders of FILTERED browse actions — app["filtered_folders"] = [{_name, label, icon?, color?,
    # desc?, views: [{_name, label, entity, filter?, icon?, iconColor?, desc?, viewType?}]}]. Each view
    # opens the entity's standard business view with appliedFilter -> a NAMED BusinessEntityBuiltInFilter
    # declared in cfg["bv_filters"] (appliedFilter is a reference, never an inline SemQL string). This is
    # how requirement-driven groupings get first-class navigation (per-catalog views, remediation queues).
    for _ff in APP.get("filtered_folders", []):
        _col = _ff.get("color","md:cyan")
        _acts=[]
        for v in _ff["views"]:
            # "view" overrides the business-view NAME (default <Entity>BusinessView) — for a custom,
            # hand-built view (e.g. a root-filtered "Assemblies" view passed through extra_objects).
            _bv=f"{PKG}.entities.{v['entity']}.business_views.{v.get('view', v['entity']+'BusinessView')}"
            _vicon=v.get("icon", ENT.get(v["entity"],{}).get("iconUrl","images://mdi/filter.svg"))
            _act={"_type":"BrowseBusinessViewAction","_name":v["_name"],"businessView":_bv,
                  "viewType":v.get("viewType","GD"),"label":v["label"],
                  "businessViewLabelOverride":v["label"],
                  "imageAlign":"MIDDLE_CENTER","imageMode":"FIT","nbRecordsBadgeVisible":True,
                  "description":v.get("desc",v["label"]),
                  "image":_vicon,"icon":_vicon,
                  "iconColor":v.get("iconColor",_col)}
            if v.get("filter"): _act["appliedFilter"]=f"{_bv}.{v['entity']}.{v['filter']}"
            _acts.append(_act)
        core_browsers.append({"_type":"FolderAction","_name":_ff["_name"],"imageAlign":"MIDDLE_CENTER",
            "imageMode":"FIT","label":_ff.get("label",_ff["_name"]),
            "image":_ff.get("icon","images://mdi/filter-variant.svg"),
            "icon":_ff.get("icon","images://mdi/filter-variant.svg"),"iconColor":_col,
            "description":_ff.get("desc",_ff.get("label",_ff["_name"])),"appActions":_acts})
    ref_browsers=[browse(f"Browse{en}",en,ENT[en].get("pluralLabel",en),ENT[en].get("iconUrl","images://mdi/book.svg"),rg.get("color","md:teal")) for en in REFERENCE_ENT]
    imports=[import_action(en) for en in allents]
    gs_views=[{"_type":"GlobalSearchBoView","_name":f"{en}s","viewType":"GD",
               "businessView":f"{PKG}.entities.{en}.business_views.{en}BusinessView",
               "searchTypeConfig":f"{PKG}.entities.{en}.business_views.{en}BusinessView.{en}.TextConfig",
               "maxResults":10,"label":ENT[en].get("pluralLabel",en)} for en in CORE]
    # App-level workflow quick-links (StartWorkflowAction, in the Quick access folder). cfg["app"]["workflow_quick_links"]
    # = [{_name,label,description,icon,iconColor,startEvent}] -> a launcher tile for a workflow start event.
    wf_quick_links = [{"_type":"StartWorkflowAction","_name":q["_name"],"label":q["label"],
        "description":q.get("description",q["label"]),"imageAlign":"MIDDLE_CENTER","imageMode":"FIT",
        "icon":q.get("icon","images://mdi/play-circle.svg"),"iconColor":q.get("iconColor","md:green"),
        "startEvent":q["startEvent"]} for q in APP.get("workflow_quick_links", [])]
    # Data-stewardship "Matching review" folder: per configured fuzzy entity, two GD browse actions filtered
    # by the view's built-in filters (suggested merges / suspect duplicates from native match metadata). Emitted
    # only when app.matching_review lists entities; adds a Stewardship nav group + root folder alongside the others.
    review_actions=[]
    for en in MATCHING_REVIEW:
        if ENT.get(en, {}).get("entityType") != "FUZZY_MATCHED": continue
        # INLINE (default): filters sit on the entity's standard business view. DEDICATED: a separate
        # matching-review business view over a stewardship collection that SHOWS the native match metadata
        # as columns — the steward can then judge a merge instead of only listing suspects.
        bv=(f"{PKG}.entities.{en}.business_views.{en}MatchingReviewBusinessView" if REVIEW_MODE=="DEDICATED"
            else f"{PKG}.entities.{en}.business_views.{en}BusinessView")
        plural=ENT[en].get("pluralLabel",en)
        review_actions += [
            {"_type":"BrowseBusinessViewAction","_name":f"Suggested{en}","businessView":bv,"viewType":"GD",
             "appliedFilter":f"{bv}.{en}.SuggestedMerges","label":L("nav_suggested",plural=plural),
             "businessViewLabelOverride":L("nav_suggested_long",plural=plural),"imageAlign":"MIDDLE_CENTER","imageMode":"FIT",
             "nbRecordsBadgeVisible":True,"description":L("nav_suggested_desc",plural=plural),
             "image":"images://mdi/lightbulb-on.svg","icon":"images://mdi/lightbulb-on.svg","iconColor":"md:deep-orange"},
            {"_type":"BrowseBusinessViewAction","_name":f"Suspect{en}","businessView":bv,"viewType":"GD",
             "appliedFilter":f"{bv}.{en}.SuspectDuplicates","label":L("nav_suspect",plural=plural),
             "businessViewLabelOverride":L("nav_suspect",plural=plural),"imageAlign":"MIDDLE_CENTER","imageMode":"FIT",
             "nbRecordsBadgeVisible":True,"description":L("nav_suspect_desc",plural=plural),
             "image":"images://mdi/account-question.svg","icon":"images://mdi/account-question.svg","iconColor":"md:deep-orange"}]
    # "Records in error" folder: one browse action per entity listed in app.error_views, on the SOURCE-with-errors
    # view for a matching entity (`SDWE`, fuzzy / ID-matched) and the AUTHORED-with-errors view for a basic one
    # (`SAWE`). `viewType` only switches the data view — the entity's existing business view is reused.
    error_actions=[]
    for en in ERROR_VIEWS:
        e = ENT.get(en)
        if not e: continue
        matching = e.get("entityType") in ("FUZZY_MATCHED","ID_MATCHED")
        plural = e.get("pluralLabel", en)
        error_actions.append({"_type":"BrowseBusinessViewAction","_name":f"Err{en}",
            "businessView":f"{PKG}.entities.{en}.business_views.{en}BusinessView",
            "viewType":"SDWE" if matching else "SAWE",
            "label":L("nav_errors",plural=plural),"businessViewLabelOverride":L("nav_errors",plural=plural),
            "imageAlign":"MIDDLE_CENTER","imageMode":"FIT","nbRecordsBadgeVisible":True,
            "description":L("nav_errors_matching_desc" if matching else "nav_errors_basic_desc",plural=plural),
            "image":e.get("iconUrl","images://mdi/alert-circle.svg"),
            "icon":e.get("iconUrl","images://mdi/alert-circle.svg"),"iconColor":"md:red"})
    steward_sub=[]
    if error_actions:
        steward_sub.append({"_type":"FolderAction","_name":"Errors","imageAlign":"MIDDLE_CENTER","imageMode":"FIT",
            "label":APP.get("errors_label",L("app_errors")),
            "image":APP.get("errors_icon","images://mdi/alert-circle.svg"),
            "icon":APP.get("errors_icon","images://mdi/alert-circle.svg"),
            "iconColor":"md:red","appActions":error_actions})
    if review_actions:
        steward_sub.append({"_type":"FolderAction","_name":"MatchingReview","imageAlign":"MIDDLE_CENTER","imageMode":"FIT",
            "label":APP.get("matching_review_label",L("app_matching_review")),
            "image":APP.get("matching_review_icon","images://mdi/magnify-scan.svg"),
            "icon":APP.get("matching_review_icon","images://mdi/magnify-scan.svg"),
            "iconColor":"md:deep-orange","appActions":review_actions})
    steward_group=([{"_type":"FolderNavGroup","_name":"Stewardship","dividerVisible":True,"labelVisible":True,
        "linkedFolder":f"{PKG}.applications.{app_name}.Root.Stewardship"}] if steward_sub else [])
    steward_folder=([{"_type":"FolderAction","_name":"Stewardship","imageAlign":"MIDDLE_CENTER","imageMode":"FIT",
        "label":APP.get("stewardship_label",L("app_stewardship")),
        "image":APP.get("stewardship_icon","images://mdi/clipboard-check-outline.svg"),
        "icon":APP.get("stewardship_icon","images://mdi/clipboard-check-outline.svg"),
        "iconColor":"md:deep-orange","description":APP.get("stewardship_desc",L("app_stewardship_desc")),
        "appActions":steward_sub}] if steward_sub else [])
    _write(os.path.join(SRC,"applications",f"{app_name}.Application.seml"), {
        "_package":f"{PKG}.applications","_type":"Application","_name":app_name,
        "label":APP.get("label",app_name),"description":APP.get("description",APP.get("label",app_name)),
        "visibility":"VISIBLE","applicationTitle":APP.get("title",app_name),
        **({"primaryColor":APP["primary_color"]} if APP.get("primary_color") else {}),
        "avatarImageUrl":APP.get("avatar","images://default/default-data-app-icon.svg"),
        "logoUrl":APP.get("logo","images://default/semarchy-logo-navy.svg"),
        "coverImageUrl":APP.get("cover","images://default/cover.png"),"favIcon":APP.get("favIcon","images://default/dm-favicon.svg"),
        "sortStrategy":"POSITION","historyBrowsingEnabled":APP.get("history_browsing",False),"historyBrowsingRequiredRole":APP.get("history_browsing_role",""),
        "defaultAction":f"{PKG}.applications.{app_name}.Root.GeneralActions.GlobalSearch",
        "documentationConfig":{"documentation":APP.get("documentation",""),
            "documentationConfigDiagrams":[{"_type":"DocumentationConfigDiagram","_name":"Main","modelDiagram":f"{PKG}.model_diagrams.MasterEntities"}]},
        "globalSearchConfig":{"displaySearchForDropdown":True,"sortBusinessViewsAlphabetically":True,"globalSearchBusinessViews":gs_views},
        "navDrawer":[
            {"_type":"FolderNavGroup","_name":"GeneralActions","dividerVisible":True,"labelVisible":False,"linkedFolder":f"{PKG}.applications.{app_name}.Root.GeneralActions"},
            {"_type":"FolderNavGroup","_name":"MasterData","dividerVisible":True,"labelVisible":NAV_LABELS,"linkedFolder":f"{PKG}.applications.{app_name}.Root.MasterData"}] + steward_group + [
            {"_type":"FolderNavGroup","_name":"Administration","dividerVisible":True,"labelVisible":NAV_LABELS,"linkedFolder":f"{PKG}.applications.{app_name}.Root.Administration"}],
        "rootFolder":{"_type":"FolderAction","_name":"Root","label":L("app_root_folder"),"image":"images://mdi/folder.svg","imageAlign":"MIDDLE_CENTER","imageMode":"FIT","appActions":[
            {"_type":"FolderAction","_name":"GeneralActions","imageAlign":"MIDDLE_CENTER","imageMode":"FIT","label":APP.get("quick_links_label",L("app_quick_links")),"appActions":[
                {"_type":"GlobalSearchAction","_name":"GlobalSearch","imageAlign":"MIDDLE_CENTER","imageMode":"FIT","description":APP.get("search_desc",L("app_search_desc")),"image":APP.get("search_icon","images://mdi/magnify.svg"),"icon":APP.get("search_icon","images://mdi/magnify.svg"),"iconColor":"md:green"},
                {"_type":"MyTasksAction","_name":"MyTasks","imageAlign":"MIDDLE_CENTER","imageMode":"FIT","badgeVisible":True,"description":APP.get("mytasks_desc",L("app_mytasks_desc")),"image":APP.get("mytasks_icon","images://mdi/inbox-multiple.svg"),"icon":APP.get("mytasks_icon","images://mdi/inbox-multiple.svg"),"iconColor":"md:green"}] + wf_quick_links},
            {"_type":"FolderAction","_name":"MasterData","imageAlign":"MIDDLE_CENTER","imageMode":"FIT","label":cg.get("label",L("app_core_group")),"image":cg.get("icon","images://mdi/folder.svg"),"icon":cg.get("icon","images://mdi/folder.svg"),"iconColor":cg.get("color","md:blue"),
             "appActions": core_browsers + [
                {"_type":"FolderAction","_name":"ReferenceData","imageAlign":"MIDDLE_CENTER","imageMode":"FIT","label":rg.get("label",L("app_ref_group")),"image":rg.get("icon","images://mdi/folder.svg"),"icon":rg.get("icon","images://mdi/folder.svg"),"iconColor":rg.get("color","md:teal"),"appActions": ref_browsers}]}] + steward_folder + [
            {"_type":"FolderAction","_name":"Administration","imageAlign":"MIDDLE_CENTER","imageMode":"FIT","label":APP.get("admin_label",L("app_admin")),"image":APP.get("admin_icon","images://mdi/bookshelf.svg"),"icon":APP.get("admin_icon","images://mdi/bookshelf.svg"),"description":APP.get("admin_desc",L("app_admin_desc")),"appActions":[
                {"_type":"OpenDocumentationAction","_name":"OpenModelDoc","iconColor":"md:grey","label":APP.get("model_doc_label",L("app_model_doc"))},
                {"_type":"BrowseEntitiesFolderAction","_name":"Entities","lineageEnabled":True},
                {"_type":"FolderAction","_name":"ImportData","icon":APP.get("import_folder_icon","images://mdi/database-import.svg"),"image":APP.get("import_folder_icon","images://default/folder-item-import.png"),"iconColor":"md:grey","imageAlign":"MIDDLE_CENTER","imageMode":"FIT","label":APP.get("import_folder_label",L("app_import_folder")),"appActions": imports}]}]}})
    # remove any placeholder default application
    dp=os.path.join(SRC,"applications","DefaultApplication.Application.seml")
    if os.path.exists(dp) and app_name != "DefaultApplication": os.remove(dp)

    # ---------------- Model jobs ----------------
    JOB_META = cfg.get("job_meta", {})   # {jobName: {"label":..., "description":...}} — friendly text for integration jobs
    def model_job(name, ents):
        meta = JOB_META.get(name, {})
        return {"_package":f"{PKG}.model_jobs","_type":T_JOB,"_name":name,"jobType":"INTEGRATION","queueName":"Default",
                "description":meta.get("description",meta.get("label",name)),
                "jobParams":[{"_name":"V_USER_ROLES","_type":"ModelJobParam","value":""}],
                "modelTasks":[{"entity":f"{PKG}.entities.{en}.{en}","_type":"ModelJobTask","_name":en,
                    "consolidatedDataEnrichmentEnabled":True,"consolidationEnabled":True,"matchEnabled":True,
                    "postConsoValidationEnabled":True,"sourceDataEnrichmentEnabled":True,"sourceValidationEnabled":True} for en in ents]}
    _write(os.path.join(SRC,"model_jobs",f"INGEST_ALL.{T_JOB}.seml"), model_job("INGEST_ALL", allents))
    if WORKFLOW_ENTITIES:
        _write(os.path.join(SRC,"model_jobs",f"INGEST_WKF.{T_JOB}.seml"), model_job("INGEST_WKF", WORKFLOW_ENTITIES))

    # ---------------- Validation workflows (per workflow entity) ----------------
    def validation_workflow(ename, e):
        wf=f"Validation{ename}"
        child_refs=[{"ref":f"{PKG}.references.{short(r['qualifiedName'])}"} for r in REFS if short(r["toEntity"])==ename]
        tp={"nextTaskAssigneeSupported":False,"nextTaskAssigneeRequired":False,"descriptionParamSupported":False,
            "commentParamSupported":False,"commentParamRequired":False,"priorityParamSupported":False,
            "dueDateParamSupported":False,"dueDateParamRequired":False,"attachmentParamSupported":False,"attachmentParamRequired":False}
        root={"entity":f"{PKG}.entities.{ename}.{ename}","_type":"RootEntity","_name":ename,"cardinality":"SINGLE_RECORD",
              "displayCard":f"{PKG}.entities.{ename}.display_cards.{ename}DisplayCard"}
        if child_refs: root["childEntities"]=child_refs
        return {"_package":f"{PKG}.workflows","_type":"Workflow","_name":wf,
            "label":L("wf_validation",entity=e.get('label',ename)),"workflowAdminRole":"DataSteward",
            "notifications":{"workflowAdminOnDueDate":False},
            "generalProperties":{"attachmentMaxFileCount":5,"attachmentMaxFileSize":10000,"attachmentMimeTypes":"*"},
            "retentionPolicy":{"retentionTimeUnit":"DAYS","retentionType":"FOREVER"},"dataScope":[root],
            "steps":[
                {"_type":"StartFromSelectionEvent","_name":"Start","position":{"x":-520,"y":-80},"label":L("wf_start"),
                 "initiatorRequiredRole":"DataSteward","defaultPriority":"NORMAL","authoredEntity":f"{PKG}.entities.{ename}.{ename}",
                 "selectionSourceType":"GOLDEN_DATA","conditionOnSelection":"1=1",
                 "startupParameters":{"attachmentParamRequired":False,"attachmentParamSupported":False,"commentParamRequired":False,
                    "commentParamSupported":False,"descriptionParamSupported":False,"dueDateParamRequired":False,"dueDateParamSupported":False,
                    "nextTaskAssigneeRequired":False,"nextTaskAssigneeSupported":False,"priorityParamSupported":False,"showWaitDialog":True},
                 "transition":{"_type":"StartEventTransition","_name":"outgoing","toStep":f"{PKG}.workflows.{wf}.Review","bendPoints":[]}},
                {"_type":"EndEvent","_name":"End","position":{"x":520,"y":-80}},
                {"_type":"UserTask","_name":"Review","label":L("wf_review_task",entity_lower=e.get('label',ename).lower()),
                 "icon":"images://mdi/clipboard-check-outline.svg","position":{"x":-260,"y":-80},
                 "application":f"{PKG}.applications.{app_name}","assigneeRequiredRole":"DataSteward",
                 "assigneeCondition":"Username=StepInstance.WorkflowInstance.InitiatorName","assigneeCanRelease":True,
                 "notificationsOnTaskAssignment":{"toAssignee":True,"toCandidates":True},
                 "notificationsOnTaskExpiration":{"taskMaxDuration":0,"toAdmin":False,"toCandidatesOrAssignee":False,"toRole":""},
                 "notificationsOnWorkflowDueDate":{"toCandidatesOrAssignee":False},"taskType":"DATA_AUTHORING",
                 "entity":f"{PKG}.entities.{ename}.{ename}","stepper":f"{PKG}.entities.{ename}.steppers.Author{ename}",
                 "myTasksConfiguration":{"collection":f"{PKG}.entities.{ename}.collection_views.{ename}CollectionView"},
                 "transitions":[
                    {"_type":"UserTaskTransition","_name":"Approve","label":L("wf_approve"),"toStep":f"{PKG}.workflows.{wf}.Publish",
                     "userTaskCompletionRequired":True,"behaviorOnTransition":"KEEP_DATA","showWaitDialog":True,"transitionParameters":dict(tp),"bendPoints":[]},
                    {"_type":"UserTaskTransition","_name":"Reject","label":L("wf_reject"),"toStep":f"{PKG}.workflows.{wf}.End",
                     "userTaskCompletionRequired":True,"behaviorOnTransition":"KEEP_DATA","showWaitDialog":True,"transitionParameters":dict(tp),
                     "bendPoints":[{"x":-30,"y":-200},{"x":210,"y":-195}]}]},
                {"_type":"SubmitAutomation","_name":"Publish","label":L("wf_publish"),"position":{"x":300,"y":-45},
                 "integrationJob":f"{PKG}.model_jobs.INGEST_WKF","submitUserExpression":"WorkflowInstance.InitiatorName",
                 "transition":{"_type":"AutomationTransition","_name":"outgoing","label":L("wf_outgoing"),"toStep":f"{PKG}.workflows.{wf}.End","bendPoints":[]}},
            ]}
    for en in WORKFLOW_ENTITIES:
        _write(os.path.join(SRC,"workflows",f"Validation{en}.Workflow.seml"), validation_workflow(en, ENT[en]))

    # ---------------- Extra (custom) workflows supplied by the project ----------------
    for wf in (extra_workflows or []):
        _write(os.path.join(SRC,"workflows",f"{wf['_name']}.Workflow.seml"), wf)

    # ---------------- Publishers ----------------
    for code, lbl in PUBLISHERS:
        _write(os.path.join(SRC,"publishers",f"{code}.Publisher.seml"),
               {"_package":f"{PKG}.publishers","_name":code,"_type":"Publisher","label":lbl,"active":True,"code":code})

    # ---------------- Fuzzy lookup rules ----------------
    # Rank/filter the candidate targets of a REFERENCE by similarity (no merge — unlike the matcher), so a
    # steward resolving the FK sees the best candidates first. cfg["fuzzy_lookups"] = [{entity, _name,
    # reference, label, lookupScore (SemQL 0-100, required), binning?, sort?, description?}]. Emitted as a
    # standalone FuzzyLookupRule per entity (like survivorship rules).
    for fl in cfg.get("fuzzy_lookups", []):
        en = fl["entity"]
        d = {"_package":f"{PKG}.entities.{en}.fuzzy_lookup_rules","_type":"FuzzyLookupRule","_name":fl["_name"],
             "entity":f"{PKG}.entities.{en}.{en}","label":fl.get("label",fl["_name"]),
             "reference":fl["reference"],"lookupScoreExpression":fl["lookupScore"]}
        if fl.get("description"): d["description"]=fl["description"]
        if fl.get("binning"): d["binningCondition"]=fl["binning"]
        if fl.get("sort"): d["sortExpression"]=fl["sort"]
        _write(os.path.join(SRC,"entities",en,"fuzzy_lookup_rules",f"{fl['_name']}.FuzzyLookupRule.seml"), d)
        # Optional focused picker collection view (ordered columns) wired via referencePickerCollectionView.
        # `pickerColumns` = ordered names; a "FDN_<toRole>" entry is a reference column, others are attributes.
        if fl.get("pickerColumns"):
            tv = _ref_target(fl["reference"]) or en          # picker view is built on the reference TARGET entity
            e = ENT[tv]; attr_dt = {short(a["qualifiedName"]): a["abstractAtomicType"] for a in e.get("atomicAttributes", [])}
            pcols=[]
            for c in fl["pickerColumns"]:
                if c.startswith("FDN_"):
                    role=c[4:]; ref=next((r for r in OUT_REFS.get(tv, []) if r["toRoleName"]==role), None)
                    col={"_type":"ReferenceColumn","_name":role,"value":c,"useCustomLabel":False,
                         "dataType":"STRING","columnAlign":"LEFT","visibleByDefault":True}
                    if ref: col["referencedEntity"]=ref["toEntity"]
                    pcols.append(col)
                else:
                    dt=attr_dt.get(c,"String")
                    pcols.append({"_type":column_type(dt),"_name":c,"value":c,"useCustomLabel":False,
                                  "dataType":col_datatype(dt),"columnAlign":"LEFT","visibleByDefault":True})
            pv=fl.get("pickerView", f"{fl['_name']}PickerView")
            _write(os.path.join(SRC,"entities",tv,"collection_views",f"{pv}.CollectionView.seml"),
                {"_package":f"{PKG}.entities.{tv}.collection_views","_type":"CollectionView","_name":pv,
                 "entity":f"{PKG}.entities.{tv}.{tv}","default":False,
                 "displayCard":f"{PKG}.entities.{tv}.display_cards.{tv}DisplayCard",
                 "gridAllowed":False,"gridColumns":4,"gridTextPosition":"BOTTOM","gridTileHeight":"1:1","gridTileLines":1,
                 "listAllowed":True,"listItemLines":1,"listShowDisplayCardAvatar":False,"listShowDivider":True,
                 "tableAllowed":True,"tableDisplayCardColumnLabel":e.get("label",tv),"tableRowLines":1,"tableShowDisplayCard":True,
                 "tableColumns":pcols})

    # ---------------- Grants ----------------
    for g in GRANTS:
        ents = allents if g.get("entities")=="ALL" else (CORE if g.get("entities")=="CORE" else g.get("entities",[]))
        filters = g.get("filters", {}); masks = g.get("field_masks", {})
        # A role rarely has the SAME access on every entity it needs: the usual shape is "write on my own
        # sub-domain, READ on the hub entity and on reference data" — a manager of one role-type must see the
        # party it hangs from without being able to edit it. `access` is the grant default;
        # `entity_access = {entity: "READ"|"READ_WRITE"}` overrides it per entity.
        acc_default = g.get("access","READ_WRITE"); acc_over = g.get("entity_access", {})
        epgs=[]
        for en in ents:
            acc = acc_over.get(en, acc_default); rw = acc == "READ_WRITE"
            epg={"_type":"EntityPrivGrant","entity":f"{PKG}.entities.{en}.{en}","_name":en,
                 "checkoutAllowed":True,"createAllowed":rw,
                 "deleteAllowed":rw,"exportAllowed":True,
                 "removeAllowed":rw,"defaultAccessType":acc}
            if en in filters: epg["filter"]=filters[en]
            if en in masks:
                epg["attributePrivGrants"]=[{"accessType":m["accessType"],"attribute":f"{PKG}.entities.{en}.{en}.{m['attribute']}"} for m in masks[en]]
            epgs.append(epg)
        grant={"_package":f"{PKG}.model_priv_grants","_name":g["role"],"_type":T_GRANT,
               "roleName":g.get("roleName", g["role"]),"label":g.get("label",g["role"]),
               "description":g.get("desc","")}
        # Model-level role flags (schema-confirmed on ModelPrivGrant). They are NOT decorative:
        # `integrationWsRole: true` is what makes the REST loads API accept the role — without it the
        # data-ingestion calls are refused, and the flag cannot be granted from the platform side
        # (it is a model privilege). Emit whatever the project declares, defaulting to absent/false.
        for flag in ("integrationWsRole","dataAdminRole","allowApiPublishingAsUser",
                     "allowDataQualityDocumentation","allowEnrichmentDocumentation"):
            if g.get(flag) is not None: grant[flag]=bool(g[flag])
        grant["entityPrivGrants"]=epgs
        _write(os.path.join(SRC,"model_priv_grants",f"{g['role']}.{T_GRANT}.seml"), grant)

    # ---------------- Extra standalone objects (verbatim; also used to OVERRIDE generated UI) ----------------
    for eo in cfg.get("extra_objects", []):
        _write(os.path.join(SRC, *eo["path"]), eo["obj"])

    print(f"Generation complete. Design language: {LANG} | LOVs: {len(model.get('lovTypes',[]))+len(EXTRA_LOVS)} | "
          f"UDTs: {len(model.get('udts',[]))} | ComplexTypes: {len(model.get('complexTypes',[]))} | Entities: {len(ENT)} | "
          f"References: {len(REFS)} | Workflows: {len(WORKFLOW_ENTITIES)+len(extra_workflows or [])} | "
          f"Extra objects: {len(cfg.get('extra_objects',[]))}")
    # A mixed-language model builds GREEN, so this is the only gate that catches it. Covers the labels
    # supplied by the model definition and by extra_objects/extra_workflows, not just the built-in ones.
    if cfg.get("language_check", True):
        check_language(LANG)
