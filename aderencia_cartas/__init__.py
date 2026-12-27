"""Aderência de Cartas: diz quais cartas e quais conjuntos de feições precisam de atualização."""


def classFactory(iface):
    from .plugin import Plugin
    return Plugin(iface)
