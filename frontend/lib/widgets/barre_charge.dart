import 'package:flutter/material.dart';

import '../outils.dart';
import '../theme.dart';

/// Une ligne « libellé · jauge · pourcentage », pour comparer des charges.
class BarreCharge extends StatelessWidget {
  final String code;
  final String libelle;
  final double valeur;
  final double maximum;
  final VoidCallback? onTap;
  const BarreCharge({super.key, required this.code, required this.libelle, required this.valeur, this.maximum = 20, this.onTap});

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 7),
        child: Row(
          children: [
            SizedBox(
              width: 150,
              child: Text.rich(
                TextSpan(children: [TextSpan(text: '$code ', style: const TextStyle(fontWeight: FontWeight.w700)), TextSpan(text: libelle)]),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
              ),
            ),
            Expanded(
              child: ClipRRect(
                borderRadius: BorderRadius.circular(5),
                child: LinearProgressIndicator(
                  value: (valeur / maximum).clamp(0.02, 1.0),
                  minHeight: 10,
                  backgroundColor: Couleurs.grisClair,
                  valueColor: const AlwaysStoppedAnimation(Couleurs.orange),
                ),
              ),
            ),
            SizedBox(width: 62, child: Text(textePourcent(valeur), textAlign: TextAlign.right, style: const TextStyle(fontWeight: FontWeight.w700))),
            if (onTap != null) const Icon(Icons.chevron_right, size: 20),
          ],
        ),
      ),
    );
  }
}

/// Une case « grand chiffre + petit libellé ».
class CaseChiffre extends StatelessWidget {
  final String valeur;
  final String libelle;
  const CaseChiffre({super.key, required this.valeur, required this.libelle});

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Container(
        margin: const EdgeInsets.symmetric(horizontal: 4),
        padding: const EdgeInsets.symmetric(vertical: 12),
        decoration: BoxDecoration(border: Border.all(color: Couleurs.grisClair, width: 1.5), borderRadius: BorderRadius.circular(10)),
        child: Column(children: [
          Text(valeur, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700)),
          Text(libelle, style: const TextStyle(fontSize: 12, color: Couleurs.gris), textAlign: TextAlign.center),
        ]),
      ),
    );
  }
}

/// Un petit titre de section en majuscules grises.
class TitreSection extends StatelessWidget {
  final String texte;
  const TitreSection(this.texte, {super.key});

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: 20, bottom: 6),
        child: Text(texte.toUpperCase(), style: const TextStyle(fontSize: 12, color: Couleurs.gris, fontWeight: FontWeight.w700, letterSpacing: 0.5)),
      );
}
