import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';

import '../modeles.dart';
import '../services/api.dart';
import '../services/position.dart';
import '../theme.dart';
import '../widgets/carte_fond.dart';
import 'destination.dart';
import 'recherche.dart';

/// Écran 1 : la carte, la position, les arrêts et les stations.
class OngletCarte extends StatefulWidget {
  final PositionUsager position;
  const OngletCarte({super.key, required this.position});

  @override
  State<OngletCarte> createState() => _OngletCarteState();
}

class _OngletCarteState extends State<OngletCarte> {
  final _controleur = MapController();
  List<Station> _arrets = [];
  List<Station> _stations = [];

  @override
  void initState() {
    super.initState();
    Future.wait([api.arrets(), api.stations()]).then((r) {
      if (!mounted) return;
      setState(() {
        _arrets = r[0];
        _stations = r[1];
      });
    });
  }

  Future<void> _chercher() async {
    final lieu = await Navigator.push<Lieu>(context, MaterialPageRoute(builder: (_) => const Recherche()));
    if (lieu != null && mounted) _allerA(lieu.nom, lieu);
  }

  void _allerA(String nom, Lieu lieu) {
    Navigator.push(context, MaterialPageRoute(builder: (_) => Destination(depart: widget.position, arrivee: lieu)));
  }

  void _detailStation(Station s) {
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      builder: (_) => Padding(
        padding: const EdgeInsets.fromLTRB(20, 0, 20, 24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(s.nom, style: const TextStyle(fontSize: 19, fontWeight: FontWeight.w700)),
            const SizedBox(height: 4),
            Text(s.type == 'bus' ? 'Arrêt de bus · lignes ${s.lignes.isEmpty ? 'non connues' : s.lignes.join(', ')}' : 'Station de taxi',
                style: const TextStyle(color: Couleurs.gris)),
            const SizedBox(height: 16),
            FilledButton(
              onPressed: () {
                Navigator.pop(context);
                _allerA(s.nom, Lieu(id: s.id, nom: s.nom, categorie: s.type, position: s.position));
              },
              child: const Text('Y aller'),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final p = widget.position;
    return Stack(
      children: [
        CarteFond(
          controleur: _controleur,
          centre: p.point,
          zoom: 16,
          couches: [
            MarkerLayer(
              markers: [
                for (final a in _arrets)
                  Marker(
                    point: a.position,
                    width: 26,
                    height: 26,
                    child: GestureDetector(
                      onTap: () => _detailStation(a),
                      child: Center(
                        child: Container(
                          width: 13,
                          height: 13,
                          decoration: BoxDecoration(color: Colors.white, shape: BoxShape.circle, border: Border.all(color: Couleurs.noir, width: 2.5)),
                        ),
                      ),
                    ),
                  ),
                for (final s in _stations)
                  Marker(
                    point: s.position,
                    width: 28,
                    height: 28,
                    child: GestureDetector(
                      onTap: () => _detailStation(s),
                      child: Container(
                        decoration: BoxDecoration(color: Couleurs.orange, borderRadius: BorderRadius.circular(6), border: Border.all(color: Colors.white, width: 2)),
                        child: const Icon(Icons.local_taxi, size: 16, color: Couleurs.noir),
                      ),
                    ),
                  ),
                marqueurPosition(p.point),
              ],
            ),
          ],
        ),
        // Barre de recherche
        Positioned(
          left: 14,
          right: 14,
          top: 10,
          child: Material(
            elevation: 3,
            borderRadius: BorderRadius.circular(28),
            child: InkWell(
              borderRadius: BorderRadius.circular(28),
              onTap: _chercher,
              child: const Padding(
                padding: EdgeInsets.symmetric(horizontal: 18, vertical: 14),
                child: Row(children: [Icon(Icons.search, color: Couleurs.gris), SizedBox(width: 10), Text('Où allez-vous ?', style: TextStyle(fontSize: 16, color: Couleurs.gris))]),
              ),
            ),
          ),
        ),
        // Légende
        Positioned(
          left: 14,
          top: 72,
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
            decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(10), border: Border.all(color: Couleurs.grisClair)),
            child: const Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(mainAxisSize: MainAxisSize.min, children: [Icon(Icons.local_taxi, size: 14, color: Couleurs.orange), SizedBox(width: 6), Text('Station de taxi', style: TextStyle(fontSize: 12))]),
                SizedBox(height: 3),
                Row(mainAxisSize: MainAxisSize.min, children: [Icon(Icons.circle_outlined, size: 14), SizedBox(width: 6), Text('Arrêt de bus', style: TextStyle(fontSize: 12))]),
              ],
            ),
          ),
        ),
        if (!p.reelle)
          Positioned(
            left: 14,
            right: 76,
            bottom: 18,
            child: Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(color: Couleurs.orangePale, borderRadius: BorderRadius.circular(10), border: Border.all(color: Couleurs.orange)),
              child: const Text('Position de démonstration : Grand Socco (GPS indisponible ou hors de Tanger-Médina).', style: TextStyle(fontSize: 12)),
            ),
          ),
        Positioned(
          right: 14,
          bottom: 18,
          child: FloatingActionButton(
            heroTag: 'recentrer',
            backgroundColor: Colors.white,
            foregroundColor: Couleurs.noir,
            onPressed: () => _controleur.move(p.point, 16),
            child: const Icon(Icons.my_location),
          ),
        ),
      ],
    );
  }
}
