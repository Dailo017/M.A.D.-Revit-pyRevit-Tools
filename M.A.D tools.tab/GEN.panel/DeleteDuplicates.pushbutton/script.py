# -*- coding: utf-8 -*-
__title__   = "Delete\nDuplicates"
__doc__     = """Version = 1.0
Date    = 01.12.2026
________________________________________________________________
Description:

Deletes the duplicated elements, keeping ONE element of each
set of duplicates:
- the elements reported in the Revit warnings ("There are
  identical instances in the same place");
- walls, ducts, pipes, conduits and cable trays that are
  identical but do not appear in that warning (same type,
  same axis, same size, same system, same phase and option).

Which one is kept:
1. An element with a tag (several tagged: one at random,
   preferring one that hosts doors / windows / families or
   that is connected to the MEP network).
2. No tag: the element that hosts doors / windows / families
   or that is connected to the MEP network.
3. Otherwise: the oldest element.

MEP networks: when a whole network was copied in place, the
elements kept can come from both copies; each one is connected
again to the neighbours of the copy that was deleted, so the
network is not cut.

Groups: when the duplicates are inside a model group, the group
type itself is cleaned, so every instance of the group is fixed
without moving. When an element outside a group duplicates a
group member, the element outside the group is deleted.
________________________________________________________________
How-To:

1. Click the button and confirm.
2. The output window lists what was deleted and what was not.
3. One Undo.
________________________________________________________________
Last Updates:
- [01.12.2026] v1.0 First release
________________________________________________________________
Author: Dailo Lorenzo Perez"""

# ╦╔╦╗╔═╗╔═╗╦═╗╔╦╗╔═╗
# ║║║║╠═╝║ ║╠╦╝ ║ ╚═╗
# ╩╩ ╩╩  ╚═╝╩╚═ ╩ ╚═╝
#==================================================
import random
from Autodesk.Revit.DB import *
from Autodesk.Revit.DB.Mechanical import Duct
from Autodesk.Revit.DB.Plumbing import Pipe
from Autodesk.Revit.DB.Electrical import Conduit, CableTray
from System.Collections.Generic import List
from pyrevit import forms, script

# ╦  ╦╔═╗╦═╗╦╔═╗╔╗ ╦  ╔═╗╔═╗
# ╚╗╔╝╠═╣╠╦╝║╠═╣╠╩╗║  ║╣ ╚═╗
#  ╚╝ ╩ ╩╩╚═╩╩ ╩╚═╝╩═╝╚═╝╚═╝
#==================================================
uidoc  = __revit__.ActiveUIDocument
doc    = uidoc.Document #type:Document
output = script.get_output()

DUPLICATE_FAILURE = BuiltInFailures.OverlapFailures.DuplicateInstances
NO_ID             = ElementId.InvalidElementId
TOL_DIGITS        = 3        # rounding of coordinates (feet) to compare geometry
GEOMETRIC_CLASSES = (Wall, Duct, Pipe, Conduit, CableTray)   # identical ones searched even without warning
SYSTEM_PARAMS     = (BuiltInParameter.RBS_PIPING_SYSTEM_TYPE_PARAM,
                     BuiltInParameter.RBS_DUCT_SYSTEM_TYPE_PARAM)
SIZE_PARAMS       = (BuiltInParameter.RBS_PIPE_DIAMETER_PARAM,       # pipes
                     BuiltInParameter.RBS_CURVE_DIAMETER_PARAM,      # round ducts
                     BuiltInParameter.RBS_CURVE_WIDTH_PARAM,         # rect. / oval ducts
                     BuiltInParameter.RBS_CURVE_HEIGHT_PARAM,
                     BuiltInParameter.RBS_CONDUIT_DIAMETER_PARAM,    # conduits
                     BuiltInParameter.RBS_CABLETRAY_WIDTH_PARAM,     # cable trays
                     BuiltInParameter.RBS_CABLETRAY_HEIGHT_PARAM)

# ╔═╗╦ ╦╔╗╔╔═╗╔╦╗╦╔═╗╔╗╔╔═╗
# ╠╣ ║ ║║║║║   ║ ║║ ║║║║╚═╗
# ╚  ╚═╝╝╚╝╚═╝ ╩ ╩╚═╝╝╚╝╚═╝
#==================================================
def id_key(eid):
    """ElementId -> int (Revit 2024+ uses .Value, older .IntegerValue)."""
    return eid.Value if hasattr(eid, "Value") else eid.IntegerValue


def merge_sets(raw_sets):
    """Merge the sets that share an element (A=B and B=C -> A=B=C)."""
    sets = []
    for ids in raw_sets:
        ids = set(ids)
        for s in [s for s in sets if s & ids]:
            ids |= s
            sets.remove(s)
        sets.append(ids)
    return [s for s in sets if len(s) > 1]


def get_warning_sets():
    """Sets of duplicated element ids from the Revit warnings."""
    raw = []
    for warning in doc.GetWarnings():
        if warning.GetFailureDefinitionId() != DUPLICATE_FAILURE:
            continue
        ids = set(id_key(i) for i in warning.GetFailingElements())
        ids.update(id_key(i) for i in warning.GetAdditionalElements())
        raw.append(ids)
    return raw


def get_geometric_sets():
    """Sets of identical walls / ducts / pipes / conduits / cable trays (Revit does not
    always warn about them: identical walls only give 'walls overlap')."""
    raw = []
    for cls in GEOMETRIC_CLASSES:
        by_sig = {}
        for el in FilteredElementCollector(doc).OfClass(cls).WhereElementIsNotElementType():
            if isinstance(el, Wall) and el.IsStackedWallMember:
                continue                                  # part of a stacked wall
            if not isinstance(el.Location, LocationCurve):
                continue
            by_sig.setdefault(signature(el), []).append(id_key(el.Id))
        raw.extend(set(v) for v in by_sig.values() if len(v) > 1)
    return raw


CURTAIN_PARTS = (int(BuiltInCategory.OST_CurtainWallPanels),
                 int(BuiltInCategory.OST_CurtainWallMullions))

def get_anchored_ids(ids):
    """Ids (among `ids`) of the elements that must not be deleted lightly:
    - they host a door / window / family (would be deleted with its host).
      Asked to the element itself (GetDependentElements), so it also works
      for doors in curtain walls. Curtain panels / mullions do not count:
      every curtain wall has them.
    - MEP elements connected to something (the network would be cut)."""
    fi_filter = ElementClassFilter(FamilyInstance)
    anchored  = set()
    for i in ids:
        el = doc.GetElement(ElementId(i))
        if el is None:
            continue
        for dep_id in el.GetDependentElements(fi_filter):
            dep = doc.GetElement(dep_id)
            if dep_id != el.Id and dep is not None and dep.Category is not None \
                    and id_key(dep.Category.Id) not in CURTAIN_PARTS:
                anchored.add(i)
                break
        if physical_links(el):
            anchored.add(i)
    return anchored


def get_connectors(el):
    """Connectors of a duct / pipe / conduit / tray (MEPCurve) or of an MEP family
    (fitting, accessory, equipment...). [] for anything else."""
    try:
        cm = el.ConnectorManager if isinstance(el, MEPCurve) else el.MEPModel.ConnectorManager
        return list(cm.Connectors) if cm else []
    except Exception:
        return []


def physical_links(el):
    """[(point, partner id)] for each physical connection of `el` (system links ignored)."""
    links = []
    for c in get_connectors(el):
        if c.ConnectorType == ConnectorType.Logical or not c.IsConnected:
            continue
        for ref in c.AllRefs:
            owner = ref.Owner
            if owner.Id == el.Id or isinstance(owner, MEPSystem) or ref.ConnectorType == ConnectorType.Logical:
                continue
            links.append((c.Origin, id_key(owner.Id)))
    return links


def free_connector(el, point):
    """The unconnected connector of `el` at `point`, or None."""
    for c in get_connectors(el):
        if c.ConnectorType != ConnectorType.Logical and not c.IsConnected and c.Origin.IsAlmostEqualTo(point):
            return c
    return None


def reconnect(links, keeper_of):
    """After deleting the duplicates, connect each keeper to the neighbours its deleted
    copy was connected to (when a whole network was copied in place, the keepers can
    come from both copies: without this, the network would be cut).
    links     : [(deleted id, point, partner id)] recorded BEFORE deleting
    keeper_of : {deleted id: kept id}
    Returns (reconnected, not reconnected)."""
    done, lost = 0, 0
    for deleted_id, point, partner_id in links:
        if doc.GetElement(ElementId(partner_id)) is None:        # partner was a duplicate too
            partner_id = keeper_of.get(partner_id)
        keeper  = doc.GetElement(ElementId(keeper_of[deleted_id]))
        partner = doc.GetElement(ElementId(partner_id)) if partner_id is not None else None
        if keeper is None or partner is None:
            continue
        c_keep, c_partner = free_connector(keeper, point), free_connector(partner, point)
        if c_keep is None or c_partner is None:
            continue                                     # already connected (other side done)
        try:
            c_keep.ConnectTo(c_partner)
            done += 1
        except Exception:
            lost += 1
    return done, lost


def get_tagged_ids():
    """Ids of every element that has at least one tag in the project."""
    tagged = set()
    for tag in FilteredElementCollector(doc).OfClass(IndependentTag):
        try:
            tagged.update(id_key(i) for i in tag.GetTaggedLocalElementIds())
        except AttributeError:                     # Revit < 2022
            tagged.add(id_key(tag.TaggedLocalElementId))
    for tag in FilteredElementCollector(doc).OfClass(SpatialElementTag):  # room / space / area tags
        for attr in ("TaggedLocalRoom", "Space", "Area"):
            try:
                el = getattr(tag, attr, None)
                if el is not None:
                    tagged.add(id_key(el.Id))
            except Exception:
                pass
    return tagged


def choose_keeper(ids, tagged, hosts):
    """Return the id (int) of the element to KEEP among the duplicates `ids`.

    ids    : list of int  - ids of the identical elements (at least 2)
    tagged : set of int   - ids of every element that has a tag
    hosts  : set of int   - ids of every element that hosts a door/window/family
                            or that is connected to the MEP network
    """
    # 1- Tagged elements first (among them, the ones that host something / are
    #    connected, so hosted doors are not deleted and networks are not cut)
    with_tag = [i for i in ids if i in tagged]
    if with_tag:
        hosting = [i for i in with_tag if i in hosts]
        return random.choice(hosting or with_tag)
    # 2- No tag: the element that hosts doors / windows / families or is connected
    hosting = [i for i in ids if i in hosts]
    if hosting:
        return random.choice(hosting)
    # 3- Nothing special: the oldest one (lowest id)
    return min(ids)


def signature(el):
    """Geometric fingerprint: identical elements (same type, same place, same
    system, same phase and design option) share it."""
    rnd = lambda p: (round(p.X, TOL_DIGITS), round(p.Y, TOL_DIGITS), round(p.Z, TOL_DIGITS))
    cat = id_key(el.Category.Id) if el.Category else None
    key = [cat, id_key(el.GetTypeId()),
           id_key(el.CreatedPhaseId), id_key(el.DemolishedPhaseId),
           id_key(el.DesignOption.Id) if el.DesignOption else None]
    for bip in SYSTEM_PARAMS:                     # two pipes on different systems are not duplicates
        prm = el.get_Parameter(bip)
        if prm is not None and prm.HasValue:
            key.append(id_key(prm.AsElementId()))
    loc = el.Location
    if isinstance(loc, LocationPoint):
        key.append(("P",) + rnd(loc.Point))
        try:
            key.append(round(loc.Rotation, TOL_DIGITS))
        except Exception:
            pass
    elif isinstance(loc, LocationCurve):
        curve = loc.Curve
        ends  = tuple(sorted(rnd(curve.GetEndPoint(i)) for i in (0, 1)))
        mid   = rnd(curve.Evaluate(0.5, True))      # tells a straight wall from an arc
        key.append(("C",) + ends + (mid,))
    if isinstance(el, MEPCurve):
        # The bounding box of a duct / pipe is not reliable (an unconnected end makes it
        # longer than its axis): compare the real sizes instead.
        for bip in SIZE_PARAMS:
            prm = el.get_Parameter(bip)
            if prm is not None and prm.HasValue:
                key.append((int(bip), round(prm.AsDouble(), TOL_DIGITS)))
    else:
        bb = el.get_BoundingBox(None)
        if bb:
            key.append(tuple(round(v, TOL_DIGITS) for v in (bb.Min.X, bb.Min.Y, bb.Min.Z,
                                                             bb.Max.X, bb.Max.Y, bb.Max.Z)))
    return tuple(key)


def members_center(group):
    """Center of the bounding box of all the members of a group."""
    mins, maxs = [], []
    for mid in group.GetMemberIds():
        bb = doc.GetElement(mid).get_BoundingBox(None)
        if bb:
            mins.append(bb.Min)
            maxs.append(bb.Max)
    if not mins:
        return None
    lo = XYZ(min(p.X for p in mins), min(p.Y for p in mins), min(p.Z for p in mins))
    hi = XYZ(max(p.X for p in maxs), max(p.Y for p in maxs), max(p.Z for p in maxs))
    return (lo + hi) / 2.0


def clean_group_type(group_type):
    """Remove the duplicated members from a model group TYPE, so every instance is fixed.

    Revit cannot delete a member of a group, nor read the rotation of a group instance.
    So: a temporary instance is placed at the origin (rotation 0 = frame of the type),
    ungrouped, cleaned and grouped again -> new type in the same frame as the old one.
    Every instance is then swapped to the new type and moved back by the difference of
    its members' bounding box (identical content, so only a translation is left).
    Returns the number of members removed from the type."""
    if group_type.GetAvailableAttachedDetailGroupTypeIds().Count:
        # Deleting the old type would delete its attached detail groups
        raise Exception("the group has attached detail groups (clean it by hand: Edit Group)")
    old_name  = Element.Name.GetValue(group_type)
    instances = [g for g in FilteredElementCollector(doc).OfClass(Group)
                 if g.GroupType.Id == group_type.Id]

    # 1- Temporary instance at the origin -> ungroup -> delete duplicates
    temp    = doc.Create.PlaceGroup(XYZ.Zero, group_type)
    members = list(temp.UngroupMembers())
    seen, extra = {}, []
    for mid in sorted(members, key=id_key):
        sig = signature(doc.GetElement(mid))
        if sig in seen:
            extra.append(mid)
        else:
            seen[sig] = mid
    if not extra:
        raise Exception("no identical members found in the group type")
    for mid in extra:
        doc.Delete(mid)
    remaining = [m for m in members if m not in extra and doc.GetElement(m) is not None]

    # 2- New type with the clean content
    new_group = doc.Create.NewGroup(List[ElementId](remaining))
    new_type  = new_group.GroupType
    doc.Regenerate()

    # 3- Swap every instance and put it back in place
    for g in instances:
        before = members_center(g)
        g.GroupType = new_type
        doc.Regenerate()
        after = members_center(g)
        if before and after and not before.IsAlmostEqualTo(after):
            ElementTransformUtils.MoveElement(doc, g.Id, before - after)

    # 4- Remove the temporary group and the old type, keep the old name
    doc.Delete(new_group.Id)
    doc.Delete(group_type.Id)
    new_type.Name = old_name
    return len(extra)


# ╔╦╗╔═╗╦╔╗╔
# ║║║╠═╣║║║║
# ╩ ╩╩ ╩╩╝╚╝
#==================================================
warning_sets   = get_warning_sets()
geometric_sets = get_geometric_sets()
dup_sets       = merge_sets(warning_sets + geometric_sets)
if not dup_sets:
    forms.alert("There are no duplicated elements in this model.", exitscript=True)

in_warnings = set().union(*warning_sets) if warning_sets else set()
n_extra     = len([s for s in dup_sets if not (s & in_warnings)])
n_elements  = sum(len(s) for s in dup_sets)
if not forms.alert("{} sets of duplicated elements found ({} elements),\n"
                   "{} of them are walls / ducts / pipes / conduits / cable trays not in the Revit warnings.\n"
                   "One element of each set will be kept.\n\nContinue?".format(len(dup_sets), n_elements, n_extra),
                   yes=True, no=True):
    script.exit()

tagged = get_tagged_ids()
hosts  = get_anchored_ids(set().union(*dup_sets))

# 1- Sort the sets: free elements / elements outside a group / duplicates inside a group type
to_delete   = []     # ids (int) of free elements to delete
keeper_of   = {}     # deleted id -> kept id (to reconnect the MEP networks)
group_types = {}     # group type id (int) -> GroupType to clean
skipped     = []     # (ids, reason)

for ids in dup_sets:
    elements  = [doc.GetElement(ElementId(i)) for i in ids]
    elements  = [e for e in elements if e is not None]
    in_group  = [e for e in elements if e.GroupId != NO_ID]
    free      = [e for e in elements if e.GroupId == NO_ID]

    if not in_group:
        free_ids = [id_key(e.Id) for e in free]
        keep = choose_keeper(free_ids, tagged, hosts)
        if keep not in free_ids:          # safety: never delete the whole set
            skipped.append((ids, "no element chosen to keep"))
            continue
        for i in free_ids:
            if i != keep:
                to_delete.append(i)
                keeper_of[i] = keep
    elif free:
        # A group member cannot be deleted: keep it, delete the copies outside the group
        to_delete.extend(id_key(e.Id) for e in free)
    elif len(set(id_key(e.GroupId) for e in in_group)) == 1:
        group = doc.GetElement(in_group[0].GroupId)
        group_types[id_key(group.GroupType.Id)] = group.GroupType
    else:
        skipped.append((ids, "duplicates in different groups"))

# MEP connections of the elements to delete (recorded before they are gone)
links = [(d, point, partner) for d in keeper_of
         for point, partner in physical_links(doc.GetElement(ElementId(d)))]

# 2- Delete (one single Undo)
deleted, failed, cleaned = 0, [], []
tg = TransactionGroup(doc, "Delete Duplicates")
tg.Start()

t = Transaction(doc, "Delete duplicated elements")
t.Start()
for i in set(to_delete):
    try:
        if doc.GetElement(ElementId(i)) is not None:
            doc.Delete(ElementId(i))
            deleted += 1
    except Exception as ex:
        failed.append((i, str(ex)))
t.Commit()

reconnected, not_reconnected = 0, 0
if links:
    t = Transaction(doc, "Reconnect MEP networks")
    t.Start()
    reconnected, not_reconnected = reconnect(links, keeper_of)
    t.Commit()

for gt in group_types.values():
    name = Element.Name.GetValue(gt)
    t = Transaction(doc, "Clean group " + name)
    t.Start()
    try:
        removed = clean_group_type(gt)
        t.Commit()
        cleaned.append((name, removed))
    except Exception as ex:
        t.RollBack()
        failed.append(("Group: " + name, str(ex)))

tg.Assimilate()

# 3- Report
output.print_md("## Delete Duplicates")
output.print_md("- Elements deleted: **{}**".format(deleted))
if reconnected or not_reconnected:
    output.print_md("- MEP connections restored: **{}**{}".format(
        reconnected, " ({} could not be restored)".format(not_reconnected) if not_reconnected else ""))
for name, removed in cleaned:
    output.print_md("- Group **{}**: {} duplicated member(s) removed from the type".format(name, removed))
if failed:
    output.print_md("### Not deleted: **{}**".format(len(failed)))
    for what, reason in failed:
        label = what if isinstance(what, str) else output.linkify(ElementId(what))
        output.print_md("- {} → {}".format(label, reason))
if skipped:
    output.print_md("### Not changed: **{}** sets".format(len(skipped)))
    for ids, reason in skipped:
        output.print_md("- {} → {}".format(output.linkify([ElementId(i) for i in ids]), reason))
