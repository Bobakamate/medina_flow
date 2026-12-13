import 'package:flutter/material.dart';

import '../theme.dart';
import '../widgets/barre_charge.dart';

/// Écran 10 : simulation de la fermeture d'un tronçon.
/// Le calcul est fait par le serveur (POST /api/simulation) : cet écran attend le branchement.
class EcranSimulation extends StatelessWidget {
  const EcranSimulation({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Simulation')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const TitreSection('Résultat'),
          const Row(children: [
            CaseChiffre(valeur: '—', libelle: 'trajets déviés'),
            CaseChiffre(valeur: '—', libelle: 'détour moyen'),
            CaseChiffre(valeur: '—', libelle: 'nœuds isolés'),
          ]),
          const SizedBox(height: 20),
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(color: Couleurs.orangePale, borderRadius: BorderRadius.circular(10)),
            child: const Text(
              'Cet écran sera actif quand l\'application sera branchée au serveur.\n\n'
              'Principe : le gestionnaire touche un tronçon pour le fermer. Le serveur recalcule les plus courts chemins sans ce tronçon '
              'et renvoie les trajets déviés, le détour moyen et les nœuds isolés.',
              style: TextStyle(fontSize: 14, height: 1.45),
            ),
          ),
        ],
      ),
    );
  }
}
