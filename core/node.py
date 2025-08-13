"""
node.py - Gestion des nœuds réseau pour le simulateur
"""

import logging
from typing import Dict, List, Optional, Tuple
from enum import Enum, auto
from .system import *
from .exceptions import *

logger = logging.getLogger(__name__)

class NodeType(Enum):
    """Types de nœuds supportés"""
    HOST = auto()
    ROUTER = auto()
    SWITCH = auto()
    FIREWALL = auto()

    @classmethod
    def from_string(cls, type_str: str):
        """Convertit une chaîne en enum NodeType"""
        type_map = {
            'host': cls.HOST,
            'router': cls.ROUTER,
            'switch': cls.SWITCH,
            'firewall': cls.FIREWALL
        }
        try:
            return type_map[type_str.lower()]
        except KeyError:
            raise NodeError(f"Invalid node type: {type_str}. Must be one of {list(type_map.keys())}")

class Node:
    """Représente un nœud réseau dans le simulateur"""
    
    def __init__(self, name: str, node_type: str = 'host'):
        """
        Args:
            name: Nom unique du nœud
            node_type: Type de nœud (str ou NodeType)
        """
        self.name = name
        self.type = NodeType.from_string(node_type) if isinstance(node_type, str) else node_type
        self.interfaces: Dict[str, Dict] = {}  # {interface_name: {'ip': str, 'state': str, 'vlan': Optional[int]}}

    def create(self) -> None:
        """Crée le namespace système pour ce nœud"""
        try:
            create_namespace(self.name)
            logger.info(f"Created node {self.name} (type: {self.type.name})")
            
            if self.is_router():
                self._configure_router()
                
        except NodeAlreadyExistsError:
            raise
        except Exception as e:
            raise NodeError(f"Failed to create node {self.name}: {str(e)}") from e

    def delete(self) -> None:
        """Supprime le namespace système de ce nœud"""
        try:
            delete_namespace(self.name)
            logger.info(f"Deleted node {self.name}")
        except NodeNotFoundError:
            raise
        except Exception as e:
            raise NodeError(f"Failed to delete node {self.name}: {str(e)}") from e

    def is_router(self) -> bool:
        """Vérifie si le nœud est un routeur"""
        return self.type == NodeType.ROUTER

    def _configure_router(self) -> None:
        """Configure les paramètres spécifiques aux routeurs"""
        try:
            enable_ip_forwarding(self.name)
            logger.info(f"Configured {self.name} as router (IP forwarding enabled)")
        except Exception as e:
            raise NodeError(f"Failed to configure router {self.name}: {str(e)}") from e

    def add_interface(self, interface_name: str, ip: Optional[str] = None, state: str = 'down') -> None:
        """Ajoute une interface virtuelle au nœud
        
        Args:
            interface_name: Nom de l'interface
            ip: Adresse IP avec masque (optionnel)
            state: État initial ('up' ou 'down')
        """
        if interface_name in self.interfaces:
            raise InterfaceError(f"Interface {interface_name} already exists on node {self.name}")
        
        self.interfaces[interface_name] = {
            'ip': ip,
            'state': state,
            'vlan': None
        }
        logger.info(f"Added interface {interface_name} to node {self.name}")

    def remove_interface(self, interface_name: str) -> None:
        """Supprime une interface du nœud"""
        if interface_name not in self.interfaces:
            raise InterfaceNotFoundError(self.name, interface_name)
        
        del self.interfaces[interface_name]
        logger.info(f"Removed interface {interface_name} from node {self.name}")

    def set_interface_ip(self, interface_name: str, ip_with_mask: str) -> None:
        """Configure une adresse IP sur une interface"""
        if interface_name not in self.interfaces:
            raise InterfaceNotFoundError(self.name, interface_name)
        
        try:
            configure_interface_ip(interface_name, ip_with_mask, self.name)
            self.interfaces[interface_name]['ip'] = ip_with_mask
            logger.info(f"Set IP {ip_with_mask} on {self.name}:{interface_name}")
        except Exception as e:
            raise InterfaceError(f"Failed to set IP on {interface_name}: {str(e)}") from e

    def set_interface_state(self, interface_name: str, state: str) -> None:
        """Modifie l'état d'une interface (up/down)"""
        if interface_name not in self.interfaces:
            raise InterfaceNotFoundError(self.name, interface_name)
        
        if state not in ('up', 'down'):
            raise InterfaceError(f"Invalid state '{state}'. Must be 'up' or 'down'")
        
        try:
            set_interface_state(interface_name, state, self.name)
            self.interfaces[interface_name]['state'] = state
            logger.info(f"Set interface {interface_name} to {state} on {self.name}")
        except Exception as e:
            raise InterfaceError(f"Failed to set state on {interface_name}: {str(e)}") from e

    def exec_command(self, command: List[str]) -> Tuple[int, str, str]:
        """Exécute une commande dans le namespace du nœud
        
        Returns:
            Tuple (return_code, stdout, stderr)
        """
        try:
            return exec_in_namespace(self.name, command)
        except Exception as e:
            raise NodeError(f"Command failed in node {self.name}: {str(e)}") from e

    def get_info(self) -> Dict:
        """Retourne les informations du nœud sous forme de dictionnaire
        
        Returns:
            {
                'name': str,
                'type': str,
                'interfaces': {
                    'eth0': {'ip': str, 'state': str, 'vlan': Optional[int]},
                    ...
                }
            }
        """
        return {
            'name': self.name,
            'type': self.type.name.lower(),
            'interfaces': self.interfaces.copy()
        }

    def __str__(self) -> str:
        """Représentation textuelle du nœud"""
        return f"Node(name={self.name}, type={self.type.name}, interfaces={len(self.interfaces)})"