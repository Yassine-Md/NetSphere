"""
Exceptions personnalisées pour net-simulator
"""

from datetime import datetime


class NetSimulatorError(Exception):
    """Exception de base pour net-simulator.
    
    Attributes:
        timestamp (str): Heure de l'erreur (auto-générée)
    """
    def __init__(self, message, error_code=999):
        super().__init__(message)
        self.error_code = error_code
        self.timestamp = datetime.now().isoformat()  # Utile pour le logging


class NodeError(NetSimulatorError):
    """Erreurs liées aux noeuds.
    
    Attributes:
        node_name (str): Nom du noeud concerné
        error_code (int): Code d'erreur (série 1000)
        suggested_actions (list[str]): Actions recommandées
    """
    def __init__(self, message, node_name=None, error_code=1000, suggested_actions=None):
        super().__init__(message, error_code)
        self.node_name = node_name
        self.suggested_actions = suggested_actions or [
            "Vérifier le nom du noeud",
            "Utiliser 'show nodes' pour lister les noeuds existants"
        ]


class NodeNotFoundError(NodeError):
    def __init__(self, node_name):
        super().__init__(
            f"Node '{node_name}' not found",
            error_code=1001 
        )


class NodeAlreadyExistsError(NodeError):
    """Erreur levée quand on tente de créer un noeud qui existe déjà.
    
    Attributes:
        node_name (str): Nom du noeud en conflit
        suggested_actions (list): Actions recommandées pour résoudre
    """
    def __init__(self, node_name):
        super().__init__(
            f"Node '{node_name}' already exists",
            error_code=1002  
        )
        self.suggested_actions = [
            "Use a different node name",
            "Delete the existing node first"
        ]


class NodeOperationError(NodeError):
    """Erreur lors d'une opération sur un noeud."""
    def __init__(self, node_name, operation):
        super().__init__(
            message=f"Operation '{operation}' failed on node '{node_name}'",
            error_code=1003
        )
        self.operation = operation


class LinkError(NetSimulatorError):
    """Erreurs liées aux liens entre noeuds.
    
    Attributes:
        endpoints (tuple): Paire de noeuds concernés
        error_code (int): Code d'erreur standardisé
        link_type (str): Type de lien (veth, bridge, etc.)
    """
    def __init__(self, message, node1=None, node2=None, error_code=2000, link_type='veth'):
        super().__init__(message, error_code)
        self.endpoints = (node1, node2)
        self.link_type = link_type


class LinkNotFoundError(LinkError):
    """Lien non trouvé entre les noeuds spécifiés."""
    def __init__(self, node1, node2):
        super().__init__(
            message=f"Link between '{node1}' and '{node2}' not found",
            node1=node1,
            node2=node2,
            error_code=2001,
            suggested_actions=[
                f"Vérifier la connexion avec 'show links'",
                f"Créer le lien avec 'link {node1} {node2}'"
            ]
        )


class LinkAlreadyExistsError(LinkError):
    """Lien existe déjà entre les noeuds."""
    def __init__(self, node1, node2):
        super().__init__(
            message=f"Link between '{node1}' and '{node2}' already exists",
            node1=node1,
            node2=node2,
            error_code=2002,
            suggested_actions=[
                f"Supprimer d'abord avec 'unlink {node1} {node2}'",
                "Vérifier les connexions existantes"
            ]
        )

class InterfaceError(NetSimulatorError):
    """Erreurs liées aux interfaces réseau.
    
    Attributes:
        node_name (str): Nom du noeud concerné
        interface_name (str): Nom de l'interface
        error_code (int): Code d'erreur standardisé (série 3000)
        interface_type (str): Type d'interface (veth, bridge, etc.)
    """
    def __init__(self, message, node_name=None, interface_name=None, 
                 error_code=3000, interface_type='veth', suggested_actions=None):
        super().__init__(message, error_code)
        self.node_name = node_name
        self.interface_name = interface_name
        self.interface_type = interface_type
        self.suggested_actions = suggested_actions or [
            "Vérifier le nom de l'interface",
            "Lister les interfaces avec 'show interfaces <node>'"
        ]


class InterfaceNotFoundError(InterfaceError):
    """Interface non trouvée sur le noeud spécifié."""
    def __init__(self, node_name, interface_name):
        super().__init__(
            message=f"Interface '{interface_name}' not found on node '{node_name}'",
            node_name=node_name,
            interface_name=interface_name,
            error_code=3001,
            suggested_actions=[
                f"Vérifier l'orthographe de '{interface_name}'",
                f"Vérifier les interfaces existantes sur {node_name}",
                "Les interfaces sont créées automatiquement lors des liens"
            ]
        )


class InterfaceAlreadyExistsError(InterfaceError):
    """Interface existe déjà avec le même nom."""
    def __init__(self, node_name, interface_name):
        super().__init__(
            message=f"Interface '{interface_name}' already exists on node '{node_name}'",
            node_name=node_name,
            interface_name=interface_name,
            error_code=3002,
            suggested_actions=[
                f"Utiliser un nom différent pour la nouvelle interface",
                f"Supprimer d'abord l'interface existante"
            ]
        )


class InterfaceConfigurationError(InterfaceError):
    """Erreur de configuration de l'interface."""
    def __init__(self, node_name, interface_name, config_type):
        super().__init__(
            message=f"Invalid {config_type} configuration for interface '{interface_name}'",
            node_name=node_name,
            interface_name=interface_name,
            error_code=3003
        )
        self.config_type = config_type
        

class InterfaceOperationError(InterfaceError):
    """Erreur lors d'une opération sur une interface."""
    def __init__(self, node_name, interface_name, operation):
        super().__init__(
            message=f"Operation '{operation}' failed on interface '{interface_name}'",
            node_name=node_name,
            interface_name=interface_name,
            error_code=3004
        )
        self.operation = operation



class SystemCommandError(NetSimulatorError):
    """Erreur lors de l'exécution d'une commande système.
    
    Attributes:
        command (str): Commande qui a échoué
        return_code (int): Code de retour
        stderr (str): Sortie d'erreur
        error_code (int): Code d'erreur standardisé (série 4000)
        context (str): Contexte d'exécution
    """
    def __init__(self, command, return_code, stderr, error_code=4000, context=None):
        # Convertit la commande en string pour l'affichage
        cmd_str = ' '.join(command) if isinstance(command, list) else str(command)
        
        super().__init__(
            message=f"Command '{cmd_str}' failed (code {return_code}): {stderr}",
            error_code=error_code
        )
        self.command = command
        self.return_code = return_code
        self.stderr = stderr.strip()
        self.context = context or "System operation"
        
        # Correction ici pour gérer list/str
        cmd_base = command[0] if isinstance(command, list) else command.split()[0]
        self.suggested_actions = [
            "Vérifier les permissions système",
            "Consulter les logs pour plus de détails",
            f"Vérifier que '{cmd_base}' est installé"  # Maintenant safe pour list/str
        ]

class PrivilegeCommandError(SystemCommandError):
    """Erreur due à des privilèges insuffisants."""
    def __init__(self, command):
        super().__init__(
            command=command,
            return_code=-1,
            stderr="This operation requires root privileges",
            error_code=4001,
            context="Privilege check"
        )
        self.suggested_actions = [
            "Lancer la commande avec sudo",
            "Exécuter le programme en tant que root"
        ]