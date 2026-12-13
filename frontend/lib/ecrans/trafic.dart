import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';

import '../modeles.dart';
import '../services/api.dart';
import '../theme.dart';
import '../widgets/carte_fond.dart';
import 'fiche_carrefour.dart';

/// Écran 5 : les tronçons chargés et les carrefours comptés.
class OngletTrafic extends StatefulWidget {
  const OngletTrafic({super.key});

  @override
  State<OngletTrafic> createState() => _OngletTraficState();
}

class _OngletTraficState extends State<OngletTrafic> {
  String _creneau = 'soir';
  List<ArcTrafic> _arcs = [];
  List<PointComptage> _points = [];

  @override
  void initState() {
    super.initState();
    api.pointsComptage().then((p) {
      if (mounted) setState(() => _points = p);
    });
    _charger();
  }

  Future<void> _charger() async {
    final a = await api.trafic(_creneau);
    if (mounted) setState(() => _arcs = a);
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
          child: SizedBox(
            width: double.infinity,
            child: SegmentedButton<String>(
              showSelectedIcon: false,
              segments: const [
                ButtonSegment(value: 'matin', label: Text('Matin')),
                ButtonSegment(value: 'soir', label: Text('Soir')),
                ButtonSegment(value: 'weekend', label: Text('Week-end')),
              ],
              selected: {_creneau},
              onSelectionChanged: (s) {
                setState(() => _creneau = s.first);
                _charger();
              },
            ),
          ),
        ),
        Expanded(
          child: CarteFond(
            centre: const LatLng(35.7730, -5.8230),
            zoom: 13,
            couches: [
              PolylineLayer(polylines: [
                for (final a in _arcs.where((a) => a.niveau == 1)) Polyline(points: a.points, color: Couleurs.orange, strokeWidth: 4),
                for (final a in _arcs.where((a) => a.niveau == 2)) Polyline(points: a.points, color: Couleurs.orangeFonce, strokeWidth: 5),
              ]),
              MarkerLayer(markers: [
                for (final p in _points)
                  Marker(
                    point: p.position,
                    width: 38,
                    height: 38,
                    child: GestureDetector(
                      onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => FicheCarrefour(point: p))),
                      child: Container(
                        alignment: Alignment.center,
                        decoration: BoxDecoration(color: Couleurs.noir, shape: BoxShape.circle, border: Border.all(color: Colors.white, width: 2.5)),
                        child: Text(p.id, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700, fontSize: 13)),
                      ),
                    ),
                  ),
              ]),
            ],
          ),
        ),
        Container(
          width: double.infinity,
          padding: const EdgeInsets.fromLTRB(16, 10, 16, 12),
          decoration: const BoxDecoration(border: Border(top: BorderSide(color: Couleurs.grisClair))),
          child: const Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(children: [
                _Legende(couleur: Couleurs.orange, texte: 'chargé'),
                SizedBox(width: 18),
                _Legende(couleur: Couleurs.orangeFonce, texte: 'très chargé'),
              ]),
              SizedBox(height: 6),
              Text(
                'Charge théorique calculée sur le graphe, identique pour les trois créneaux tant que les comptages ne sont pas saisis. '
                'Points noirs : carrefours comptés, à toucher pour voir le détail.',
                style: TextStyle(fontSize: 12, color: Couleurs.gris, height: 1.35),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

class _Legende extends StatelessWidget {
  final Color couleur;
  final String texte;
  const _Legende({required this.couleur, required this.texte});

  @override
  Widget build(BuildContext context) {
    return Row(children: [
      Container(width: 22, height: 6, decoration: BoxDecoration(color: couleur, borderRadius: BorderRadius.circular(3))),
      const SizedBox(width: 6),
      Text(texte, style: const TextStyle(fontSize: 13)),
    ]);
  }
}
