"""Erreurs métier, converties en réponses JSON {"detail": "..."} par main.py."""


class ErreurMetier(Exception):
    status_code = 500

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class NonTrouve(ErreurMetier):
    status_code = 404


class NonAuthentifie(ErreurMetier):
    status_code = 401


class Conflit(ErreurMetier):
    status_code = 409


class ServiceIndisponible(ErreurMetier):
    status_code = 503


class NonImplemente(ErreurMetier):
    status_code = 501

    def __init__(self, message: str = "Cette route n'est pas encore disponible hors mode fictif (développement en cours)."):
        super().__init__(message)
