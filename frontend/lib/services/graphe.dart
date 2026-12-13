import 'package:collection/collection.dart';
import 'package:latlong2/latlong.dart';

/// Le graphe du réseau, embarqué dans l'application pour la démonstration.
/// Avec le serveur, ce calcul sera fait par pgRouting : ce fichier ne servira plus.
class Arc {
  final int debut;
  final int fin;
  final int longueurM;
  final bool sensUnique;
  final double chargePct;
  final int niveau;
  final List<LatLng> trace;
  const Arc(this.debut, this.fin, this.longueurM, this.sensUnique, this.chargePct, this.niveau, this.trace);
}

class Graphe {
  final List<LatLng> noeuds;
  final List<Arc> arcs;
  late final List<List<int>> _arcsDuNoeud;

  Graphe(this.noeuds, this.arcs) {
    _arcsDuNoeud = List.generate(noeuds.length, (_) => <int>[]);
    for (var i = 0; i < arcs.length; i++) {
      _arcsDuNoeud[arcs[i].debut].add(i);
      _arcsDuNoeud[arcs[i].fin].add(i);
    }
  }

  factory Graphe.depuisJson(Map<String, dynamic> j) {
    final noeuds = (j['noeuds'] as List).map((c) => LatLng((c[1] as num).toDouble(), (c[0] as num).toDouble())).toList();
    final arcs = (j['arcs'] as List).map((a) {
      final trace = (a[6] as List).map((c) => LatLng((c[1] as num).toDouble(), (c[0] as num).toDouble())).toList();
      return Arc(a[0] as int, a[1] as int, a[2] as int, a[3] == 1, (a[4] as num).toDouble(), a[5] as int, trace);
    }).toList();
    return Graphe(noeuds, arcs);
  }

  static const _distance = Distance();

  /// Le nœud du graphe le plus proche d'un point.
  int noeudLePlusProche(LatLng p) {
    var meilleur = 0;
    var dMin = double.infinity;
    for (var i = 0; i < noeuds.length; i++) {
      final dLat = noeuds[i].latitude - p.latitude;
      final dLon = (noeuds[i].longitude - p.longitude) * 0.81; // cos(35,8°)
      final d = dLat * dLat + dLon * dLon;
      if (d < dMin) {
        dMin = d;
        meilleur = i;
      }
    }
    return meilleur;
  }

  double distanceAuNoeud(LatLng p, int noeud) => _distance.as(LengthUnit.Meter, p, noeuds[noeud]);

  /// Plus court chemin (Dijkstra). À pied, on ignore les sens uniques.
  /// Renvoie le tracé et la longueur en mètres, ou null si aucun chemin.
  ({List<LatLng> trace, int longueurM})? plusCourtChemin(int depart, int arrivee, {required bool respecterSens}) {
    final dist = List<double>.filled(noeuds.length, double.infinity);
    final arcPrecedent = List<int>.filled(noeuds.length, -1);
    final file = PriorityQueue<(double, int)>((a, b) => a.$1.compareTo(b.$1));
    dist[depart] = 0;
    file.add((0, depart));
    while (file.isNotEmpty) {
      final (d, u) = file.removeFirst();
      if (u == arrivee) break;
      if (d > dist[u]) continue;
      for (final i in _arcsDuNoeud[u]) {
        final a = arcs[i];
        if (respecterSens && a.sensUnique && a.debut != u) continue;
        final v = a.debut == u ? a.fin : a.debut;
        final nd = d + a.longueurM;
        if (nd < dist[v]) {
          dist[v] = nd;
          arcPrecedent[v] = i;
          file.add((nd, v));
        }
      }
    }
    if (dist[arrivee].isInfinite) return null;
    // Remonter de l'arrivée au départ, en mettant chaque tracé dans le bon sens.
    final morceaux = <List<LatLng>>[];
    var courant = arrivee;
    while (courant != depart) {
      final a = arcs[arcPrecedent[courant]];
      final versCourant = a.fin == courant;
      morceaux.add(versCourant ? a.trace : a.trace.reversed.toList());
      courant = versCourant ? a.debut : a.fin;
    }
    final trace = <LatLng>[for (final m in morceaux.reversed) ...m];
    return (trace: trace, longueurM: dist[arrivee].round());
  }
}
