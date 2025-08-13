

"""
cli.py - Interface en ligne de commande minimale
"""

"""
@click.option('--type', ...) : 
Ajoute une option modifiable (flag) à la commande.

Paramètres clés :

    --type : Nom de l'option (format --nom_option).

    type=click.Choice(['host', 'router']) : Restreint les valeurs possibles.

    default='host' : Valeur par défaut si non spécifiée.

----------------
...etc.

"""

"""
package Python à venir pour créer des interfaces de ligne de commande 
d'une manière composable avec le moins de code possible
"""
import click

from .node import Node
from .link import Link
from .system import list_namespaces, delete_namespace

@click.group()
def cli():
    """NetSimulator CLI - Gestion basique des nœuds et liens"""
    pass

# Ce décorateur transforme une fonction Python en commande CLI.
@cli.command() # <- Transforme 'add_node' en commande CLI ( Permet d'appeler la fonction depuis le terminal : python cli.py add-node mon_noeud --type=router)
@click.argument('node_name')  # Définit un argument obligatoire pour la commande.
@click.option('--type', type=click.Choice(['host', 'router']), default='host')
def add_node(node_name, type):
    """Crée un nouveau nœud"""
    try:
        node = Node(node_name, type)
        node.create()
        click.echo(f"Node {node_name} ({type}) créé avec succès")
    except Exception as e:
        click.echo(f"Erreur: {str(e)}", err=True)

"""
cli.py - Interface en ligne de commande minimale (version améliorée)
"""

import click
import uuid
from .node import Node
from .link import Link

@click.group()
def cli():
    """NetSimulator CLI - Gestion basique des nœuds et liens"""
    pass

@cli.command()
@click.argument('node_name')
@click.option('--type', type=click.Choice(['host', 'router']), default='host')
def add_node(node_name, type):
    """Crée un nouveau nœud"""
    try:
        node = Node(node_name, type)
        node.create()
        click.echo(f"Node {node_name} ({type}) créé avec succès")
    except Exception as e:
        click.echo(f"Erreur: {str(e)}", err=True)

@cli.command()
@click.argument('node1')
@click.argument('node2')
@click.option('--interface1', default=None, help='Nom interface nœud 1 (auto si non spécifié)')
@click.option('--interface2', default=None, help='Nom interface nœud 2 (auto si non spécifié)')
def add_link(node1, node2, interface1, interface2):
    """Connecte deux nœuds avec génération automatique des noms d'interfaces"""
    try:
        # Générer des noms d'interfaces sûrs si non spécifiés
        if not interface1:
            interface1 = f"v-{node1}-{uuid.uuid4().hex[:2]}"
        if not interface2:
            interface2 = f"v-{node2}-{uuid.uuid4().hex[:2]}"
            
        # Vérifier que les noms ne sont pas des interfaces système
        reserved_names = ['eth0', 'eth1', 'lo', 'wlan0', 'wlan1', 'enp0s3', 'ens33']
        if interface1 in reserved_names or interface2 in reserved_names:
            click.echo(f"Erreur: Noms d'interfaces réservés détectés. Utilisation des noms auto-générés.", err=True)
            interface1 = f"veth-{node1}-{uuid.uuid4().hex[:6]}"
            interface2 = f"veth-{node2}-{uuid.uuid4().hex[:6]}"
        
        link = Link(node1, interface1, node2, interface2)
        link.create()
        click.echo(f"Lien créé: {node1}:{interface1} <-> {node2}:{interface2}")
    except Exception as e:
        click.echo(f"Erreur: {str(e)}", err=True)


@cli.command()
@click.argument('node')
@click.argument('interface')
@click.argument('ip_with_mask')
def set_ip(node, interface, ip_with_mask):
    """Configure une IP sur une interface"""
    try:
        Node(node).set_interface_ip(interface, ip_with_mask)
        click.echo(f"IP {ip_with_mask} configurée sur {node}:{interface}")
    except Exception as e:
        click.echo(f"Erreur: {str(e)}", err=True)


@cli.command()
def show_links():
    """Affiche tous les liens réseau actifs"""
    try:
        links = Link.list_veth_pairs()
        
        if not links:
            click.echo("Aucun lien actif")
            return
        
        click.echo("Liens actifs:")
        click.echo("-" * 50)
        for link_info in links:
            click.echo(f"  {link_info['interface1']}@{link_info['peer1']} <-> "
                      f"{link_info['interface2']}@{link_info['peer2']}")
            if link_info['namespace1']:
                click.echo(f"    Namespace1: {link_info['namespace1']}")
            if link_info['namespace2']:
                click.echo(f"    Namespace2: {link_info['namespace2']}")
            click.echo()
            
    except Exception as e:
        click.echo(f"Erreur lors de l'affichage des liens: {str(e)}", err=True)



@cli.command()
def list_nodes():
    """Liste tous les nœuds existants (namespaces)"""
    try:
        namespaces = list_namespaces()
        
        if not namespaces:
            click.echo("Aucun nœud (namespace) trouvé")
            return
            
        click.echo(f"Nœuds existants ({len(namespaces)}):")
        click.echo("-" * 30)
        
        for namespace in namespaces:
            click.echo(f"  • {namespace} ")
                
    except Exception as e:
        click.echo(f"Erreur lors de la liste des nœuds: {str(e)}", err=True)


@cli.command()
@click.option('--confirm', '-y', is_flag=True, help='Confirmer automatiquement la suppression')
def cleanup(confirm):
    """Nettoie tous les namespaces créés"""
    try:
        namespaces = list_namespaces()
        
        if not namespaces:
            click.echo("Aucun namespace à nettoyer")
            return
            
        click.echo(f"Namespaces trouvés: {', '.join(namespaces)}")
        
        if not confirm:
            if not click.confirm(f"Voulez-vous vraiment supprimer tous les {len(namespaces)} namespaces ?"):
                click.echo("Opération annulée")
                return
        
        success_count = 0
        error_count = 0
        
        for namespace in namespaces:
            try:
                delete_namespace(namespace)
                click.echo(f"✓ Namespace '{namespace}' supprimé")
                success_count += 1
            except Exception as e:
                click.echo(f"✗ Erreur suppression '{namespace}': {str(e)}", err=True)
                error_count += 1
        
        click.echo(f"\nRésumé: {success_count} supprimés, {error_count} erreurs")
        
        if success_count > 0:
            click.echo("Nettoyage terminé avec succès")
        
    except Exception as e:
        click.echo(f"Erreur lors du nettoyage: {str(e)}", err=True)

if __name__ == '__main__':
    cli()