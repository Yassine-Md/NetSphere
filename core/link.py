"""
link.py - Gestion des liens réseau entre nœuds (version corrigée)
"""

import logging
from typing import Dict, List, Optional, Tuple
from .system import (
    check_interface_exists,
    create_veth_pair,
    move_interface_to_namespace,
    set_interface_state,
    delete_interface,
    namespace_exists,
    list_namespaces,
    list_interfaces_in_namespace,
)
from .exceptions import LinkError, NodeNotFoundError, InterfaceNotFoundError, LinkAlreadyExistsError

logger = logging.getLogger(__name__)

class Link:
    """Représente une connexion réseau entre deux interfaces de nœuds"""
    
    def __init__(self, node1: str, interface1: str, node2: str, interface2: str):
        """
        Args:
            node1: Nom du premier nœud
            interface1: Nom de l'interface sur le premier nœud
            node2: Nom du second nœud
            interface2: Nom de l'interface sur le second nœud
        """
        self.node1 = node1
        self.interface1 = interface1
        self.node2 = node2
        self.interface2 = interface2

    def create(self) -> None:
        """Crée physiquement le lien entre les nœuds"""
        
        # 1. Vérifier que les nœuds existent
        if not namespace_exists(self.node1):
            raise NodeNotFoundError(self.node1)
        if not namespace_exists(self.node2):
            raise NodeNotFoundError(self.node2)
        
        # 2. Vérifier que le lien n'existe pas déjà
        if self.exists():
            raise LinkAlreadyExistsError(self.node1, self.node2)
        
        # 3. Nettoyer les interfaces existantes si nécessaire
        self._cleanup_existing_interfaces()
        
        try:
            # 4. Création de la paire veth
            logger.info(f"Creating veth pair: {self.interface1} <-> {self.interface2}")
            create_veth_pair(self.interface1, self.interface2)
            
            # 5. Déplacement dans les namespaces
            logger.info(f"Moving {self.interface1} to namespace {self.node1}")
            move_interface_to_namespace(self.interface1, self.node1)
            
            logger.info(f"Moving {self.interface2} to namespace {self.node2}")
            move_interface_to_namespace(self.interface2, self.node2)
            
            # 6. Activation des interfaces
            logger.info(f"Bringing up interface {self.interface1} in {self.node1}")
            set_interface_state(self.interface1, "up", self.node1)
            
            logger.info(f"Bringing up interface {self.interface2} in {self.node2}")
            set_interface_state(self.interface2, "up", self.node2)
            
            logger.info(f"Successfully created link: {self}")
            
        except Exception as e:
            logger.error(f"Failed to create link {self}: {str(e)}")
            self._cleanup()
            raise LinkError(f"Failed to create link: {str(e)}") from e

    def exists(self) -> bool:
        """Vérifie si le lien existe physiquement dans le système
        
        Un lien existe si les deux interfaces existent dans leurs namespaces respectifs
        """
        try:
            # Pour vérifier dans un namespace, on utilise exec_in_namespace
            from .system import exec_in_namespace
            
            # Vérifier interface1 dans node1
            ret1, _, _ = exec_in_namespace(self.node1, ['ip', 'link', 'show', self.interface1])

            # Vérifier interface2 dans node2
            ret2, _, _ = exec_in_namespace(self.node2, ['ip', 'link', 'show', self.interface2])
                
            return ret1 == 0 and ret2 == 0
            
        except Exception as e:
            logger.debug(f"Error checking if link exists: {e}")
            return False

    def delete(self) -> None:
        """Supprime proprement le lien"""
        if not self.exists():
            raise LinkError(f"Cannot delete non-existent link: {self}")
        
        try:
            # Supprimer une interface veth supprime automatiquement sa paire
            from .system import exec_in_namespace
            
            # Essayer de supprimer depuis le premier namespace
            ret_code, _, stderr = exec_in_namespace(
                self.node1, 
                ['ip', 'link', 'delete', self.interface1]
            )
            
            if ret_code != 0:
                # Si ça échoue, essayer depuis le second
                ret_code, _, stderr = exec_in_namespace(
                    self.node2, 
                    ['ip', 'link', 'delete', self.interface2]
                )
                
                if ret_code != 0:
                    raise LinkError(f"Failed to delete link: {stderr}")
            
            logger.info(f"Deleted link: {self}")
            
        except Exception as e:
            raise LinkError(f"Failed to delete link: {str(e)}") from e

    def _cleanup_existing_interfaces(self) -> None:
        """Nettoie les interfaces existantes avant création"""
        
        # Vérifier et nettoyer les interfaces dans l'espace global
        if check_interface_exists(self.interface1):
            logger.warning(f"Interface {self.interface1} exists globally, deleting...")
            try:
                delete_interface(self.interface1)
            except Exception as e:
                logger.warning(f"Could not delete existing {self.interface1}: {e}")
        
        if check_interface_exists(self.interface2):
            logger.warning(f"Interface {self.interface2} exists globally, deleting...")
            try:
                delete_interface(self.interface2)
            except Exception as e:
                logger.warning(f"Could not delete existing {self.interface2}: {e}")
        
        # Vérifier et nettoyer dans les namespaces
        from .system import exec_in_namespace
        
        for node, interface in [(self.node1, self.interface1), (self.node2, self.interface2)]:
            try:
                ret_code, _, _ = exec_in_namespace(node, ['ip', 'link', 'show', interface])
                if ret_code == 0:  # Interface exists in namespace
                    logger.warning(f"Interface {interface} exists in {node}, deleting...")
                    exec_in_namespace(node, ['ip', 'link', 'delete', interface])
            except Exception as e:
                logger.debug(f"Could not check/clean {interface} in {node}: {e}")

    def _cleanup(self) -> None:
        """Nettoyage des ressources en cas d'échec"""
        logger.info("Cleaning up failed link creation...")
        
        # Nettoyer dans l'espace global d'abord
        for interface in [self.interface1, self.interface2]:
            try:
                if check_interface_exists(interface):
                    delete_interface(interface)
                    logger.debug(f"Cleaned up global interface {interface}")
            except Exception as e:
                logger.debug(f"Could not clean global interface {interface}: {e}")
        
        # Nettoyer dans les namespaces
        from .system import exec_in_namespace
        
        for node, interface in [(self.node1, self.interface1), (self.node2, self.interface2)]:
            try:
                ret_code, _, _ = exec_in_namespace(node, ['ip', 'link', 'show', interface])
                if ret_code == 0:
                    exec_in_namespace(node, ['ip', 'link', 'delete', interface])
                    logger.debug(f"Cleaned up {interface} from {node}")
            except Exception as e:
                logger.debug(f"Could not clean {interface} from {node}: {e}")

    def get_peer_node(self, node_name: str) -> Optional[str]:
        """Trouve le nœud connecté à partir d'un nœud donné"""
        if node_name == self.node1:
            return self.node2
        elif node_name == self.node2:
            return self.node1
        return None

    def get_interface_name(self, node_name: str) -> Optional[str]:
        """Récupère le nom de l'interface pour un nœud donné"""
        if node_name == self.node1:
            return self.interface1
        elif node_name == self.node2:
            return self.interface2
        return None
    

    def list_veth_pairs() -> List[Dict]:
        """Liste toutes les paires veth actives dans les namespaces créés avec 'ip netns add'"""
        try:
            # 1. Lister tous les namespaces du système
            namespaces = list_namespaces()  # on peut ajouter le default namespace si nécessaire lorsqu'il y a des communication entre les ns et l'hote 
            
            # 2. Dictionnaire pour stocker toutes les interfaces veth avec leurs index
            all_veths = {}  # {index: {'name': 'veth-name', 'namespace': 'ns', 'peer_index': peer_idx, 'state': 'UP/DOWN'}}
            
            # 3. Liste pour stocker les paires veth
            veth_pairs = []
                    
            # 5. Parcourir tous les namespaces (y compris le défaut)
            for ns in namespaces:
                try:
                    interfaces = list_interfaces_in_namespace(ns)
                    
                    for iface in interfaces:
                        index, name_info = iface
                        
                        # Extraire le nom de l'interface et l'index du peer
                        if '@if' in name_info:
                            # Format: "veth-name@if4" où 4 est l'index du peer
                            name = name_info.split('@if')[0]
                            peer_index = int(name_info.split('@if')[1])
                        else:
                            # Si pas de @if, ce n'est probablement pas une veth
                            continue

                        # Obtenir l'état de l'interface (pour commencer afficher l'état toujours UP)
                        state = 'UP'
                        
                        all_veths[index] = {
                            'name': name,
                            'namespace': ns ,
                            'peer_index': peer_index,
                            'state': state
                        }
                            
                except Exception as e:
                    continue
            
            # 6. Créer les paires en associant chaque veth avec son peer
            processed_pairs = set()
            
            for index, veth_info in all_veths.items():
                peer_index = veth_info['peer_index']
                
                # Vérifier si le peer existe dans notre liste
                if peer_index in all_veths:
                    # Créer une clé unique pour éviter les doublons (ordre des index)
                    pair_key = tuple(sorted([index, peer_index]))
                    
                    if pair_key not in processed_pairs:
                        peer_info = all_veths[peer_index]
                        
                        # Vérifier que c'est bien une paire bidirectionnelle
                        if peer_info['peer_index'] == index:
                            veth_pair = {
                                'interface1': veth_info['name'],
                                'interface2': peer_info['name'],
                                'peer1': peer_info['name'],
                                'peer2': veth_info['name'],
                                'namespace1': veth_info['namespace'],
                                'namespace2': peer_info['namespace'],
                                'state1': veth_info['state'],
                                'state2': peer_info['state']
                            }
                            
                            veth_pairs.append(veth_pair)
                            processed_pairs.add(pair_key)
            
            return veth_pairs
            
        except Exception as e:
            print(f"Erreur lors de la liste des paires veth: {e}")
            return []
    

    def involves_node(self, node_name: str) -> bool:
        """Vérifie si le lien concerne un nœud spécifique"""
        return node_name in (self.node1, self.node2)

    def get_endpoints(self) -> Tuple[Tuple[str, str], Tuple[str, str]]:
        """Retourne les deux extrémités du lien"""
        return ((self.node1, self.interface1), (self.node2, self.interface2))

    def get_info(self) -> Dict:
        """Retourne les informations du lien sous forme de dictionnaire"""
        return {
            'node1': self.node1,
            'interface1': self.interface1,
            'node2': self.node2,
            'interface2': self.interface2,
            'exists': self.exists()
        }

    def __str__(self) -> str:
        """Représentation textuelle du lien"""
        return f"{self.node1}:{self.interface1} <-> {self.node2}:{self.interface2}"
    
    def __repr__(self) -> str:
        """Représentation technique"""
        return f"Link({self.node1}:{self.interface1}, {self.node2}:{self.interface2})"
    



