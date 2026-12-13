import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';

import '../modeles.dart';
import '../outils.dart';
import '../theme.dart';
import '../widgets/carte_fond.dart';

/// Écran 3 : le tracé sur la carte, la durée et la distance.
class EcranItineraire extends StatelessWidget {
  final Itineraire itineraire;
  final String titre;
  final String depart;
  final String arrivee;
  const EcranItineraire({super.key, required this.itineraire, required this.titre, required this.depart, required this.arrivee});

  @override
  Widget build(BuildContext context) {
    final it = itineraire;
    return Scaffold(
      appBar: AppBar(title: Text(titre)),
      body: Column(
        children: [
          Expanded(
            child: CarteFond(
              cadrage: CameraFit.bounds(bounds: LatLngBounds.fromPoints(it.trace), padding: const EdgeInsets.all(50)),
              couches: [
                PolylineLayer(polylines: [
                  Polyline(points: it.trace, color: Colors.white, strokeWidth: 9),
                  Polyline(points: it.trace, color: Couleurs.orange, strokeWidth: 5.5),
                ]),
                MarkerLayer(markers: [marqueurPosition(it.trace.first), marqueurDestination(it.trace.last)]),
              ],
            ),
          ),
          Container(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 20),
            decoration: const BoxDecoration(color: Colors.white, border: Border(top: BorderSide(color: Couleurs.grisClair))),
            child: SafeArea(
              top: false,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      _Chiffre(valeur: '${it.dureeMin} min', libelle: 'durée'),
                      _Chiffre(valeur: texteDistance(it.distanceM), libelle: 'distance'),
                      _Chiffre(valeur: heureArrivee(it.dureeMin), libelle: 'arrivée'),
                    ],
                  ),
                  const SizedBox(height: 14),
                  Row(children: [const Icon(Icons.circle, size: 12, color: Couleurs.bleuPosition), const SizedBox(width: 10), Expanded(child: Text(depart))]),
                  const SizedBox(height: 8),
                  Row(children: [const Icon(Icons.circle, size: 12, color: Couleurs.noir), const SizedBox(width: 10), Expanded(child: Text(arrivee, style: const TextStyle(fontWeight: FontWeight.w700)))]),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Chiffre extends StatelessWidget {
  final String valeur;
  final String libelle;
  const _Chiffre({required this.valeur, required this.libelle});

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Column(
        children: [
          Text(valeur, style: const TextStyle(fontSize: 21, fontWeight: FontWeight.w700)),
          Text(libelle, style: const TextStyle(fontSize: 12, color: Couleurs.gris)),
        ],
      ),
    );
  }
}
