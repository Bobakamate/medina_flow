import 'package:flutter/material.dart';

import '../modeles.dart';
import '../services/api.dart';
import '../theme.dart';

/// Recherche d'une destination. Renvoie le lieu choisi à l'écran précédent.
class Recherche extends StatefulWidget {
  const Recherche({super.key});

  @override
  State<Recherche> createState() => _RechercheState();
}

class _RechercheState extends State<Recherche> {
  List<Lieu> _resultats = [];

  @override
  void initState() {
    super.initState();
    _chercher('');
  }

  Future<void> _chercher(String q) async {
    final r = await api.lieux(q);
    if (mounted) setState(() => _resultats = r);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: TextField(
          autofocus: true,
          onChanged: _chercher,
          decoration: const InputDecoration(hintText: 'Où allez-vous ?', border: InputBorder.none, focusedBorder: InputBorder.none),
        ),
      ),
      body: _resultats.isEmpty
          ? const Center(child: Text('Aucun lieu trouvé.', style: TextStyle(color: Couleurs.gris)))
          : ListView.separated(
              itemCount: _resultats.length,
              separatorBuilder: (_, _) => const Divider(height: 1),
              itemBuilder: (_, i) {
                final l = _resultats[i];
                return ListTile(
                  leading: const Icon(Icons.place_outlined),
                  title: Text(l.nom),
                  subtitle: Text(l.categorie),
                  onTap: () => Navigator.pop(context, l),
                );
              },
            ),
    );
  }
}
