import 'package:latlong2/latlong.dart';

// Les objets échangés avec l'API. Les noms des champs suivent le contrat du backend.

LatLng _position(Map<String, dynamic> j) => LatLng((j['lat'] as num).toDouble(), (j['lon'] as num).toDouble());

class Lieu {
  final int id;
  final String nom;
  final String categorie;
  final LatLng position;
  const Lieu({required this.id, required this.nom, required this.categorie, required this.position});

  factory Lieu.depuisJson(Map<String, dynamic> j) =>
      Lieu(id: j['id'] as int, nom: j['nom'] as String, categorie: (j['categorie'] ?? '') as String, position: _position(j['position']));
}

/// Une station de taxi ou un arrêt de bus. [type] vaut 'taxi' ou 'bus'.
class Station {
  final int id;
  final String nom;
  final String type;
  final List<String> lignes;
  final LatLng position;
  final int? distanceM;
  const Station({required this.id, required this.nom, required this.type, required this.position, this.lignes = const [], this.distanceM});

  /// Lit un élément GeoJSON de /api/arrets ou /api/stations.
  factory Station.depuisGeoJson(Map<String, dynamic> f, String type) {
    final c = f['geometry']['coordinates'] as List;
    final p = f['properties'] as Map<String, dynamic>;
    return Station(
      id: p['id'] as int,
      nom: p['nom'] as String,
      type: type,
      lignes: ((p['lignes'] ?? const []) as List).cast<String>(),
      position: LatLng((c[1] as num).toDouble(), (c[0] as num).toDouble()),
    );
  }

  Station avecDistance(int d) => Station(id: id, nom: nom, type: type, position: position, lignes: lignes, distanceM: d);
}

class Itineraire {
  final String mode; // 'pied' ou 'voiture'
  final int distanceM;
  final int dureeMin;
  final List<LatLng> trace;
  const Itineraire({required this.mode, required this.distanceM, required this.dureeMin, required this.trace});
}

class Branche {
  final String code;
  final String rue;
  final String direction;
  final double chargePct;
  const Branche({required this.code, required this.rue, required this.direction, required this.chargePct});

  factory Branche.depuisJson(Map<String, dynamic> j) => Branche(
        code: j['code'] as String,
        rue: j['rue'] as String,
        direction: (j['direction'] ?? '') as String,
        chargePct: (j['charge_pct'] as num).toDouble(),
      );
}

class PointComptage {
  final String id;
  final String nom;
  final LatLng position;
  final double chargePct;
  final double? debitVh; // rempli quand les comptages seront saisis
  final String? causeObservee;
  final List<Branche> branches;
  const PointComptage({
    required this.id,
    required this.nom,
    required this.position,
    required this.chargePct,
    required this.branches,
    this.debitVh,
    this.causeObservee,
  });

  factory PointComptage.depuisJson(Map<String, dynamic> j) => PointComptage(
        id: j['id'] as String,
        nom: j['nom'] as String,
        position: _position(j['position']),
        chargePct: (j['charge_pct'] as num).toDouble(),
        debitVh: (j['debit_vh'] as num?)?.toDouble(),
        causeObservee: j['cause_observee'] as String?,
        branches: (j['branches'] as List).map((b) => Branche.depuisJson(b)).toList(),
      );
}

/// Un tronçon coloré sur la carte du trafic. [niveau] : 1 = chargé, 2 = très chargé.
class ArcTrafic {
  final List<LatLng> points;
  final int niveau;
  final double chargePct;
  const ArcTrafic({required this.points, required this.niveau, required this.chargePct});
}

class Indicateurs {
  final int noeuds;
  final int arcs;
  final int composantes;
  final double beta;
  final double gamma;
  final double alpha;
  const Indicateurs({required this.noeuds, required this.arcs, required this.composantes, required this.beta, required this.gamma, required this.alpha});

  factory Indicateurs.depuisJson(Map<String, dynamic> j) => Indicateurs(
        noeuds: j['noeuds'] as int,
        arcs: j['arcs'] as int,
        composantes: j['composantes_connexes'] as int,
        beta: (j['beta'] as num).toDouble(),
        gamma: (j['gamma'] as num).toDouble(),
        alpha: (j['alpha'] as num).toDouble(),
      );
}
