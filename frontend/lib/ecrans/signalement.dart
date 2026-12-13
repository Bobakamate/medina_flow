import 'package:flutter/material.dart';

import '../services/api.dart';
import '../services/position.dart';
import '../theme.dart';
import '../widgets/barre_charge.dart';

/// Écran 6 : signaler un problème sur le réseau.
class OngletSignalement extends StatefulWidget {
  final PositionUsager position;
  const OngletSignalement({super.key, required this.position});

  @override
  State<OngletSignalement> createState() => _OngletSignalementState();
}

class _OngletSignalementState extends State<OngletSignalement> {
  static const _types = ['Embouteillage', 'Accident', 'Travaux', 'Route fermée'];
  String _type = _types.first;
  final _commentaire = TextEditingController();
  bool _envoi = false;

  @override
  void dispose() {
    _commentaire.dispose();
    super.dispose();
  }

  Future<void> _envoyer() async {
    setState(() => _envoi = true);
    await api.envoyerSignalement(type: _type, position: widget.position.point, commentaire: _commentaire.text);
    if (!mounted) return;
    setState(() => _envoi = false);
    _commentaire.clear();
    ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Signalement enregistré (démonstration : rien n\'est envoyé au serveur).')));
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 20),
      children: [
        const TitreSection('Type'),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final t in _types)
              ChoiceChip(
                label: Text(t),
                selected: _type == t,
                showCheckmark: false,
                selectedColor: Couleurs.orangePale,
                side: BorderSide(color: _type == t ? Couleurs.orange : Couleurs.grisClair, width: _type == t ? 2 : 1),
                onSelected: (_) => setState(() => _type = t),
              ),
          ],
        ),
        const TitreSection('Lieu'),
        ListTile(
          contentPadding: const EdgeInsets.symmetric(horizontal: 12),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10), side: const BorderSide(color: Couleurs.grisClair)),
          leading: const Icon(Icons.my_location),
          title: Text(widget.position.reelle ? 'Ma position' : 'Ma position · Grand Socco'),
        ),
        const TitreSection('Commentaire (facultatif)'),
        TextField(controller: _commentaire, maxLines: 3, decoration: const InputDecoration(hintText: 'Que se passe-t-il ?')),
        const SizedBox(height: 10),
        const Text('La photo sera ajoutée quand l\'application sera branchée au serveur. Le signalement apparaît sur la carte après validation par le gestionnaire.',
            style: TextStyle(fontSize: 12, color: Couleurs.gris, height: 1.4)),
        const SizedBox(height: 20),
        FilledButton(onPressed: _envoi ? null : _envoyer, child: Text(_envoi ? 'Envoi…' : 'Envoyer')),
      ],
    );
  }
}
