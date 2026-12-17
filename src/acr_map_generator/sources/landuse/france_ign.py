"""France (with Corsica): the BD TOPO's woods, scrub and cemeteries, the farm parcels of the RPG, the protected wetlands
and peat bogs (BCAE 2) and the BD Forêt's grassland, as polygons.

IGN's Géoplateforme WFS (no account, no key). No map of France has all of it: the BD TOPO draws what is wooded and
nothing between, the RPG (Registre parcellaire graphique) is the parcels farmers declare for the EU's aid, each with its
crop. The grass of the high mountains that nobody declares is in the BD Forêt. Ground in none of them (roads, villages,
gardens, rock) has no class.

They overlap, so each sort has its level, set by what stands there on the LiDAR canopy height (nine places, 144 km²):

- pastures lie under the BD TOPO's woods and scrub: a pasture's parcel goes over the groves in it, a mountain one over
  whole forests (trees on 68 to 86 % of where the two meet);
- what is ploughed, sown or planted lies over them: such a parcel in a wood is a wood felled since the map was drawn, the
  rest of the overlap the crowns at its edge (half of it has trees). Not over a grove (Bois), which is drawn tree by tree;
- wetlands lie between the pastures and the woods. The BD TOPO's vineyards and orchards are older and coarser than the
  parcels': below them, as is the BD Forêt.

A permanent pasture where a wood was felled stays a wood: nothing in the maps tells it from a wooded one.

RPG.LATEST is the last edition (2025 in December 2026), one parcel an object. 1 to 3 s a layer. As with IGN's WMS, a
request is at times never answered while the same one asked again is: the first try is short.

Licence: Etalab Licence Ouverte 2.0 (attribution: IGN).
"""

from __future__ import annotations

from ...core.land_cover import FIELD, VINEYARD
from ...core.registry import SourceInfo, register
from ..terrain.ign_lidarhd import CRS, ENVELOPE
from .wfs import Layer, WfsLandUse

# BD TOPO zone_de_vegetation, `nature` (all there are in December 2026; some overseas only)
VEGETATION = {
    "Bois": "forest",  # a grove
    "Forêt fermée de feuillus": "forest",
    "Forêt fermée mixte": "forest",
    "Forêt fermée de conifères": "forest_conifer",
    "Peupleraie": "forest",
    "Forêt ouverte": "scrub",  # single trees (10-40 % of the ground) over grass and bushes
    "Lande ligneuse": "scrub",
    "Lande herbacée": "meadow",
    "Haie": "",  # hedges: too narrow for the ground's triangles in the game
    "Vigne": VINEYARD,
    "Verger": "meadow",
    "Houblonnière": FIELD,  # hops
    "Rizière": FIELD,
    **dict.fromkeys(("Bananeraie", "Canne à sucre", "Mangrove", "Zone arborée"), ""),  # overseas
}
# BD Forêt V2, `tfv_g11`: only its grassland, which the BD TOPO has not; the rest of it is in the BD TOPO, newer
FOREST_MAP = {
    "Formation herbacée": "meadow",
    **dict.fromkeys(
        (
            "Forêt fermée feuillus",
            "Forêt fermée conifères",
            "Forêt fermée mixte",
            "Forêt fermée sans couvert arboré",
            "Forêt ouverte feuillus",
            "Forêt ouverte conifères",
            "Forêt ouverte mixte",
            "Forêt ouverte sans couvert arboré",
            "Peupleraie",
            "Lande",
        ),
        "",
    ),
}


def _crops(codes: str, name: str) -> dict[str, str]:
    return dict.fromkeys(codes.split(), name)


SOWN_GRASS = "PTR MLG LUZ TRE SAI LOT MLF MLC VES GRA"  # for a few years, between crops
# the RPG's crop codes, `code_cultu` (layer RPG.LATEST:codes_cultures, all 144 of the 2025 edition)
CROPS = {
    # cereals, maize, rice, oil and protein crops, beets, vegetables, flowers, herbs, lavender, tree nurseries
    **_crops(
        "BTH BTP MID MIS ORH ORP AVH AVP BDH BDP CAG CAH EPE MCR MCS MLT SGH SGP SOG SRS TTH TTP RIZ "
        "CZH CZP TRN ARA LIH LIP OAG OEI OHR SOJ FEV FVL FVP LDH LDP MPC PAG PHF PHI PHS PPR LEC PCH "
        "CHV CSE LIF AFG CPL GES MOH AAR AME ARP BTN CML FNU HBL LAV MOT PPP PRF PSL TAB VNL PME CSA "
        "AIL ART CAR CCN CEL CHU EPI FLA FLP FRA HPC LBF MDI MLO NVT OIG PHF POR POT PTC PVP RDI TOM TBT "
        "CID CIT MSW PEP PEV SHD",
        FIELD,
    ),
    # grass, hay of clover and lucerne, fallow land and strips of grass, orchards (the ground under the trees)
    **_crops("PPH SPH JAC JNO BOR BTA BFS", "meadow"),
    **_crops(SOWN_GRASS, "meadow"),
    **_crops("AGR CBT PFR PRU PVT PWT VRG NOS NOX OLI TRU", "meadow"),
    **_crops("VRC", VINEYARD),
    **_crops("SPL SIN", "scrub"),  # rough grazing, mostly bushes; the same not used this year
    **_crops("CAE CEE CTG SBO TCR", "forest"),  # grazed chestnut and oak woods, chestnuts, planted wood
    **_crops("SAG", "wetland"),  # reeds
    **_crops("SNU", "soil"),  # runs of pigs and poultry
    # not farmed this year (yards, heaps, works), greenhouses, salt pans; plantations overseas
    **_crops("SNE CSS MRS ACP ANA BCA BEF CAC", ""),
}
# what cannot stand in a wood: over the BD TOPO's
TILLED = {k for k, name in CROPS.items() if name in (FIELD, VINEYARD)} | set(SOWN_GRASS.split())


class FranceIgn(WfsLandUse):
    info = SourceInfo(
        id="ign_bdtopo_rpg",
        kind="landuse",
        title="IGN BD TOPO, BD Forêt, farm parcels (RPG) and wetlands (BCAE 2)",
        coverage="France incl. Corsica",
        licence="Etalab Licence Ouverte 2.0",
        attribution="© IGN – BD TOPO, BD Forêt, RPG, BCAE (Etalab 2.0)",
        url="https://geoservices.ign.fr/bdtopo",
        country="FR",
        envelope=ENVELOPE,
    )
    url = "https://data.geopf.fr/wfs/ows"
    crs = CRS
    layers = (
        Layer("LANDCOVER.FORESTINVENTORY.V2:formation_vegetale", "id", "tfv_g11", FOREST_MAP, level=-2),
        Layer("RPG.LATEST:parcelles_graphiques", "num_parcel", "code_cultu", CROPS, levels=dict.fromkeys(TILLED, 3)),
        Layer(
            "TOURBIERES_ZONES-HUMIDES.BCAE:bcae",
            "",
            "type_zone",
            {"tourbière": "wetland", "tourbiere": "wetland", "zone humide effective": "wetland"},
            level=1,
        ),
        Layer(
            "BDTOPO_V3:zone_de_vegetation",
            "cleabs",
            "nature",
            VEGETATION,
            level=2,
            levels={"Vigne": -1, "Verger": -1, "Bois": 4},
        ),
        Layer("BDTOPO_V3:cimetiere", "cleabs", "", {"": "yard"}, level=5),
    )
    timeouts = ((10, 20), (10, 60))


register(FranceIgn())
