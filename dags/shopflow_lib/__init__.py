"""Bibliothèque du fil rouge ShopFlow.

Le code métier vit ici, SANS dépendance à Airflow : il est testable et exécutable
seul (Jour 1), puis orchestré par les DAG (Jour 2). C'est une bonne pratique :
le DAG décrit le "quand" et le "dans quel ordre", la bibliothèque le "quoi".
"""
