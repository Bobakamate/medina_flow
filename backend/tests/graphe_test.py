"""Graphe fictif de test (partagé par les tests d'intégration). Aucune donnée réelle.

Graphe (x : longitude, y : latitude ; tout est en EPSG:4326, nœuds espacés d'environ 2 km) :

        H(-5.92,35.82)
         ^  107 : sens unique A -> H
         |
    A ------101------ B ------102------ C        y = 35.80
    |                 |
   103               104
    |                 |
    D ===105 (courbe, sens unique D -> E)=== E   y = 35.78      F ==106/108== G   (île, y = 35.72)

Arcs à double sens : 101, 102, 103, 104, 106, 108. Sens uniques : 105 (D vers E, avec un sommet intermédiaire) et 107 (A vers H).
charge_pct : 101 -> 20, 102 -> 50, 103 -> 30, 104 -> 80, 105 -> 10, 106 -> 20, 107 -> 20, 108 -> NULL (non classable).
Un comptage sur l'arc 101 : 3 tranches x 150 véhicules (entrant) le matin = 600 véh/h.
"""

from app.services.geo import LatLon

A, B, C, D, E =(-5.90, 35.80), (-5.88, 35.80), (-5.86, 35.80), (-5.90, 35.78), (-5.88, 35.78)
F, G, H = (-5.76, 35.72), (-5.74, 35.72), (-5.92, 35.82)
MILIEU_105 = (-5.89, 35.775)


def _ll(noeud):
    """(lon, lat) -> LatLon, car l'API reçoit lat,lon."""
    return LatLon(noeud[1], noeud[0])


def _ligne(*points):
    return "ST_GeomFromText('LINESTRING(" + ", ".join(f"{x} {y}" for x, y in points) + ")', 4326)"


GRAPHE = f"""
INSERT INTO noeud (id, geom) VALUES
  (1, ST_SetSRID(ST_MakePoint({A[0]}, {A[1]}), 4326)), (2, ST_SetSRID(ST_MakePoint({B[0]}, {B[1]}), 4326)),
  (3, ST_SetSRID(ST_MakePoint({C[0]}, {C[1]}), 4326)), (4, ST_SetSRID(ST_MakePoint({D[0]}, {D[1]}), 4326)),
  (5, ST_SetSRID(ST_MakePoint({E[0]}, {E[1]}), 4326)), (6, ST_SetSRID(ST_MakePoint({F[0]}, {F[1]}), 4326)),
  (7, ST_SetSRID(ST_MakePoint({G[0]}, {G[1]}), 4326)), (8, ST_SetSRID(ST_MakePoint({H[0]}, {H[1]}), 4326));

-- long_m et les coûts sont recalculés par PostGIS juste après (cout_inverse = -1 : sens inverse interdit).
INSERT INTO arc (id, source, target, long_m, sens, cout, cout_inverse, charge_pct, geom) VALUES
  (101, 1, 2, 0, 'double', 0, 0, 20, {_ligne(A, B)}),
  (102, 2, 3, 0, 'double', 0, 0, 50, {_ligne(B, C)}),
  (103, 1, 4, 0, 'double', 0, 0, 30, {_ligne(A, D)}),
  (104, 2, 5, 0, 'double', 0, 0, 80, {_ligne(B, E)}),
  (105, 4, 5, 0, 'unique', 0, -1, 10, {_ligne(D, MILIEU_105, E)}),
  (106, 6, 7, 0, 'double', 0, 0, 20, {_ligne(F, G)}),
  (107, 1, 8, 0, 'unique', 0, -1, 20, {_ligne(A, H)}),
  (108, 6, 7, 0, 'double', 0, 0, NULL, {_ligne(F, G)});
UPDATE arc SET long_m = ST_Length(geom::geography), cout = ST_Length(geom::geography),
               cout_inverse = CASE WHEN cout_inverse = -1 THEN -1 ELSE ST_Length(geom::geography) END;

-- Un comptage sur l'arc 101 : 3 tranches x 150 véhicules (entrant) = 450 en 45 min = 600 véh/h au matin.
INSERT INTO point_comptage (id, nom, noeud_id, geom) VALUES ('P1', 'Test', 1, ST_SetSRID(ST_MakePoint({A[0]}, {A[1]}), 4326));
INSERT INTO branche (id, point_id, code, rue, direction, arc_id) VALUES (1, 'P1', 'B1', 'Rue test', 'est', 101);
INSERT INTO comptage (branche_id, jour, creneau, tranche, sens, type_vehicule, nombre) VALUES
  (1, '2026-03-10', 'matin', 1, 'entrant', 'voiture', 150),
  (1, '2026-03-10', 'matin', 2, 'entrant', 'voiture', 150),
  (1, '2026-03-10', 'matin', 3, 'entrant', 'voiture', 150);
"""
