"""
system.py - Gestion des opérations système bas niveau pour net-simulator

Ce module fournit les fonctions essentielles pour manipuler :
- Les namespaces réseau Linux
- Les interfaces virtuelles (veth)
- La configuration IP
- Les commandes système sécurisées
"""

import subprocess
import logging
from typing import List, Optional, Tuple
from .exceptions import (
    SystemCommandError,
    PrivilegeCommandError,
    NodeOperationError,
    InterfaceOperationError,
    NodeNotFoundError,
    NodeAlreadyExistsError,
)

logger = logging.getLogger(__name__)

# --------------------------------------------------
# Fonctions utilitaires internes
# --------------------------------------------------

def check_root():
    """Vérifie que l'utilisateur a les droits root"""
    import os
    if os.geteuid() != 0:
        raise PrivilegeCommandError("Operation requires root privileges")

def run_command(cmd: List[str], check: bool = True) -> Tuple[int, str, str]:
    """
    Exécute une commande système de manière sécurisée
    
    Args:
        cmd: Commande sous forme de liste (ex: ['ip', 'link'])
        check: Si True, lève une exception en cas d'échec
    
    Returns:
        Tuple (return_code, stdout, stderr)
    
    Raises:
        SystemCommandError: Si la commande échoue et check=True
    """
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=check
        )
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    
    except subprocess.CalledProcessError as e:
        error = SystemCommandError(
            command=e.cmd,
            return_code=e.returncode,
            stderr=e.stderr
        )
        logger.error(f"Command failed: {error}")
        raise error from e

# --------------------------------------------------
# Gestion des namespaces
# --------------------------------------------------

def create_namespace(name: str) -> None:
    """Crée un namespace réseau
    
    Args:
        name: Nom du namespace à créer
    
    Raises:
        SystemCommandError: Si la création échoue
        NodeAlreadyExistsError: Si le namespace existe déjà
    """
    if namespace_exists(name):
        raise NodeAlreadyExistsError(name)
    
    try:
        run_command(['ip', 'netns', 'add', name])
        logger.info(f"Namespace created: {name}")
    except SystemCommandError as e:
        raise NodeOperationError(name, "create") from e

def delete_namespace(name: str) -> None:
    """Supprime un namespace réseau
    
    Args:
        name: Nom du namespace à supprimer
    
    Raises:
        SystemCommandError: Si la suppression échoue
        NodeNotFoundError: Si le namespace n'existe pas
    """
    if not namespace_exists(name):
        raise NodeNotFoundError(name)
    
    try:
        run_command(['ip', 'netns', 'del', name])
        logger.info(f"Namespace deleted: {name}")
    except SystemCommandError as e:
        raise NodeOperationError(name, "delete") from e

def list_namespaces() -> List[str]:
    """Liste tous les namespaces réseau existants
    
    Returns:
        Liste des noms de namespaces
    """
    _, stdout, _ = run_command(['ip', 'netns', 'list'], check=False)
    return [line.split()[0] for line in stdout.splitlines() if line.strip()]

def list_interfaces_in_namespace(namespace: Optional[str] = None) -> List[tuple[int, str]]:
    """
    Liste les interfaces dans un namespace donné avec leur index.

    Args:
        namespace: Nom du namespace (None pour l'espace global)

    Returns:
        Liste de tuples (index, nom_interface)
    """
    cmd = ['ip', 'link', 'show']
    if namespace:
        cmd = ['ip', 'netns', 'exec', namespace] + cmd

    _, stdout, _ = run_command(cmd, check=False)

    interfaces = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line or line.startswith("link/"):
            continue

        # Exemple: "5: v-routeur1-1f@if4: <BROADCAST,...>"
        parts = line.split(":")
        if len(parts) >= 3:
            try:
                idx = int(parts[0])  # index avant le premier :
                name = parts[1].strip()
                if name != "lo":  # filtrer loopback
                    interfaces.append((idx, name))
            except ValueError:
                pass

    return interfaces

def namespace_exists(name: str) -> bool:
    """Vérifie si un namespace existe
    
    Args:
        name: Nom du namespace à vérifier
    
    Returns:
        True si le namespace existe, False sinon
    """
    try:
        namespaces = list_namespaces()
        # Vérification que la liste est bien une liste de chaînes
        if not isinstance(namespaces, list):
            logger.error(f"list_namespaces returned unexpected type: {type(namespaces)}")
            return False
        return name in namespaces
    except Exception as e:
        logger.error(f"Error checking if namespace exists: {e}")
        return False

# --------------------------------------------------
# Gestion des interfaces
# --------------------------------------------------

def create_veth_pair(veth1: str, veth2: str) -> None:
    """Crée une paire d'interfaces veth connectées
    
    Args:
        veth1: Nom de la première interface
        veth2: Nom de la seconde interface
    
    Raises:
        SystemCommandError: Si la création échoue
    """
    try:
        run_command(['ip', 'link', 'add', veth1, 'type', 'veth', 'peer', 'name', veth2])
        logger.info(f"Created veth pair: {veth1} <-> {veth2}")
    except SystemCommandError as e:
        raise InterfaceOperationError(None, veth1, "create") from e

def move_interface_to_namespace(interface: str, namespace: str) -> None:
    """Déplace une interface vers un namespace
    
    Args:
        interface: Nom de l'interface
        namespace: Nom du namespace cible
    
    Raises:
        SystemCommandError: Si le déplacement échoue
    """
    try:
        run_command(['ip', 'link', 'set', interface, 'netns', namespace])
        logger.info(f"Moved {interface} to namespace {namespace}")
    except SystemCommandError as e:
        raise InterfaceOperationError(namespace, interface, "move") from e

def set_interface_state(interface: str, state: str, namespace: Optional[str] = None) -> None:
    """Modifie l'état d'une interface (up/down)
    
    Args:
        interface: Nom de l'interface
        state: 'up' ou 'down'
        namespace: Namespace cible (optionnel)
    
    Raises:
        ValueError: Si state n'est pas up/down
        SystemCommandError: Si la commande échoue
    """
    if state not in ('up', 'down'):
        raise ValueError(f"Invalid state: {state}. Must be 'up' or 'down'")
    
    cmd = ['ip', 'link', 'set', interface, state]
    if namespace:
        cmd = ['ip', 'netns', 'exec', namespace] + cmd
    
    try:
        run_command(cmd)
        logger.info(f"Interface {interface} set {state}" + (f" in {namespace}" if namespace else ""))
    except SystemCommandError as e:
        raise InterfaceOperationError(namespace, interface, f"set {state}") from e

def configure_interface_ip(interface: str, ip_with_mask: str, namespace: Optional[str] = None, action: str = 'add') -> None:
    """Configure ou supprime une IP sur une interface
    
    Args:
        interface: Nom de l'interface
        ip_with_mask: Adresse IP avec masque (ex: '10.0.0.1/24')
        namespace: Namespace cible (optionnel)
        action: 'add' ou 'del'
    
    Raises:
        ValueError: Si action n'est pas add/del
        SystemCommandError: Si la commande échoue
    """
    if action not in ('add', 'del'):
        raise ValueError(f"Invalid action: {action}. Must be 'add' or 'del'")
    
    cmd = ['ip', 'addr', action, ip_with_mask, 'dev', interface]
    if namespace:
        cmd = ['ip', 'netns', 'exec', namespace] + cmd
    
    try:
        run_command(cmd)
        logger.info(f"IP {ip_with_mask} {action} on {interface}" + (f" in {namespace}" if namespace else ""))
    except SystemCommandError as e:
        raise InterfaceOperationError(namespace, interface, f"ip {action}") from e

# --------------------------------------------------
# Fonctions avancées
# --------------------------------------------------

def enable_ip_forwarding(namespace: Optional[str] = None) -> None:
    """Active le forwarding IP
    
    Args:
        namespace: Namespace cible (optionnel)
    
    Raises:
        SystemCommandError: Si la commande échoue
    """
    cmd = ['sysctl', '-w', 'net.ipv4.ip_forward=1']
    if namespace:
        cmd = ['ip', 'netns', 'exec', namespace] + cmd
    
    try:
        run_command(cmd)
        logger.info("Enabled IP forwarding" + (f" in {namespace}" if namespace else ""))
    except SystemCommandError as e:
        ctx = namespace or "host"
        raise NodeOperationError(ctx, "enable forwarding") from e

def exec_in_namespace(namespace: str, command: List[str]) -> Tuple[int, str, str]:
    """Exécute une commande dans un namespace
    
    Args:
        namespace: Namespace cible
        command: Commande à exécuter (liste)
    
    Returns:
        Tuple (return_code, stdout, stderr)
    """
    cmd = ['ip', 'netns', 'exec', namespace] + command
    return run_command(cmd, check=False)

def ping(target_ip: str, count: int = 3, namespace: Optional[str] = None) -> Tuple[bool, str]:
    """Exécute un ping vers une IP
    
    Args:
        target_ip: IP cible
        count: Nombre de paquets (défaut: 3)
        namespace: Namespace source (optionnel)
    
    Returns:
        Tuple (success, output)
    """
    cmd = ['ping', '-c', str(count), target_ip]
    
    if namespace:
        return_code, stdout, stderr = exec_in_namespace(namespace, cmd)
    else:
        return_code, stdout, stderr = run_command(cmd, check=False)
    
    return (return_code == 0), stdout if return_code == 0 else stderr

def get_interface_info(namespace: str) -> str:
    """Récupère les informations des interfaces d'un namespace
    
    Args:
        namespace: Namespace cible
    
    Returns:
        Sortie de la commande 'ip addr show'
    """
    _, stdout, _ = exec_in_namespace(namespace, ['ip', 'addr', 'show'])
    return stdout

def check_interface_exists(interface_name: str) -> bool:
    """Vérifie physiquement si une interface existe"""
    try:
        run_command(['ip', 'link', 'show', interface_name])
        return True
    except SystemCommandError:
        return False
    
def delete_interface(interface_name: str) -> None:
    """Supprime une interface réseau
    
    Args:
        interface_name: Nom de l'interface à supprimer
        
    Raises:
        SystemCommandError: Si la suppression échoue
    """
    try:
        run_command(['ip', 'link', 'delete', interface_name])
        logger.info(f"Deleted interface: {interface_name}")
    except SystemCommandError as e:
        raise InterfaceOperationError(None, interface_name, "delete") from e
    