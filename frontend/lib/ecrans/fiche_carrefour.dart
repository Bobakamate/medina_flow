import 'package:flutter/material.dart';

import '../modeles.dart';
import '../outils.dart';
import '../theme.dart';
import '../widgets/barre_charge.dart';

/// Écran 9 : le détail d'un carrefour compté.
class FicheCarrefour extends StatelessWidget {
  final PointComptage point;
  const FicheCarrefour({super.key, required this.point});

  @override
  Widget build(BuildContext context) {
    final branches = [...point.branches]..sort((a, b) => b.chargePct.compareTo(a.chargePct));
    final maximum = branches.isEmpty ? 20.0 : (branches.first.chargePct < 1 ? 1.0 : branches.first.chargePct);
    return Scaffold(
      appBar: AppBar(title: Text('${point.id} · ${point.nom}')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Row(children: [
            CaseChiffre(valeur: point.debitVh == null ? '—' : point.debitVh!.round().toString(), libelle: 'véh. / heure'),
            CaseChiffre(valeur: textePourcent(point.chargePct), libelle: 'charge théorique'),
            CaseChiffre(valeur: '${point.branches.length}', libelle: 'branches'),
          ]),
          const TitreSection('Charge théorique par branche'),
          for (final b in branches) BarreCharge(code: b.code, libelle: b.rue, valeur: b.chargePct, maximum: maximum),
          const TitreSection('Cause observée'),
          Text(point.causeObservee ?? 'À remplir avec la fiche carrefour du terrain.', style: const TextStyle(color: Couleurs.gris)),
          const SizedBox(height: 20),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(color: Couleurs.orangePale, borderRadius: BorderRadius.circular(10)),
            child: const Text(
              'La charge théorique est la part des plus courts trajets du réseau qui passent par la branche. '
              'Le débit en véhicules par heure et les types de véhicules s\'afficheront quand les comptages seront saisis.',
              style: TextStyle(fontSize: 13, height: 1.4),
            ),
          ),
        ],
      ),
    );
  }
}
