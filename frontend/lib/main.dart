import 'package:flutter/material.dart';

import 'ecrans/accueil.dart';
import 'theme.dart';

void main() => runApp(const MedinaFlow());

class MedinaFlow extends StatelessWidget {
  const MedinaFlow({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Medina Flow',
      debugShowCheckedModeBanner: false,
      theme: themeApplication(),
      home: const Accueil(),
    );
  }
}
