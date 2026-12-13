import 'package:flutter/material.dart';

import '../modeles.dart';
import '../services/api.dart';
import '../theme.dart';
import '../widgets/barre_charge.dart';
import 'fiche_carrefour.dart';
import 'simulation.dart';

/// Écran 8 : la vue d'ensemble du gestionnaire.
class TableauDeBord extends StatefulWidget {
  const TableauDeBord({super.key});

  @override
  State<TableauDeBord> createState() => _TableauDeBordState();
}

class _TableauDeBordState extends State<TableauDeBord> {
  Indicateurs? _indicateurs;
  List<PointComptage> _points = [];

  @override
  void initState() {
    super.initState();
    api.indicateurs().then((i) {
      if (mounted) setState(() => _indicateurs = i);
    });
    api.pointsComptage().then((p) {
      if (mounted) setState(() => _points = p);
    });
  }

  String _decimale(double v) => v.toStringAsFixed(2).replaceAll('.', ',');

  @override
  Widget build(BuildContext context) {
    final ind = _indicateurs;
    return Scaffold(
      appBar: AppBar(title: const Text('Réseau')),
      body: ind == null
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Row(children: [
                  CaseChiffre(valeur: '${ind.noeuds}', libelle: 'nœuds'),
                  CaseChiffre(valeur: '${ind.arcs}', libelle: 'arcs'),
                  CaseChiffre(valeur: '${_points.length}', libelle: 'points comptés'),
                ]),
                const SizedBox(height: 8),
                Row(children: [
                  CaseChiffre(valeur: _decimale(ind.beta), libelle: 'β  arcs par nœud'),
                  CaseChiffre(valeur: _decimale(ind.gamma), libelle: 'γ  connectivité'),
                  CaseChiffre(valeur: _decimale(ind.alpha), libelle: 'α  boucles'),
                ]),
                const TitreSection('Carrefours comptés, du plus chargé au moins chargé'),
                for (final p in _points)
                  BarreCharge(
                    code: p.id,
                    libelle: p.nom,
                    valeur: p.chargePct,
                    onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => FicheCarrefour(point: p))),
                  ),
                const SizedBox(height: 6),
                const Text('Charge théorique : part des plus courts trajets qui passent par le carrefour. Elle sera remplacée par le débit compté.',
                    style: TextStyle(fontSize: 12, color: Couleurs.gris, height: 1.4)),
                const SizedBox(height: 24),
                OutlinedButton.icon(
                  icon: const Icon(Icons.block),
                  label: const Text('Simuler une fermeture'),
                  onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const EcranSimulation())),
                ),
              ],
            ),
    );
  }
}
