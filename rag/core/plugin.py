#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Sistema di plugin per estendere le funzionalità del framework RAG.
Consente di aggiungere facilmente nuovi componenti senza modificare il codice esistente.
"""

import os
import sys
import importlib
import inspect
import logging
from typing import Dict, Any, List, Type, Callable, Optional, TypeVar, Generic, Union
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

T = TypeVar('T')

class Plugin(Generic[T], ABC):
    """Classe base per tutti i plugin."""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Nome univoco del plugin."""
        pass
    
    @property
    @abstractmethod
    def version(self) -> str:
        """Versione del plugin."""
        pass
    
    @property
    def description(self) -> str:
        """Descrizione del plugin."""
        return ""
    
    @property
    def dependencies(self) -> List[str]:
        """Elenco di dipendenze del plugin."""
        return []


class PluginManager(Generic[T]):
    """Gestisce il caricamento e l'utilizzo dei plugin."""
    
    def __init__(self, base_class: Type[T], plugin_dirs: List[str] = None):
        """
        Inizializza il gestore dei plugin.
        
        Args:
            base_class: Classe base che i plugin devono estendere
            plugin_dirs: Directory dove cercare i plugin
        """
        self.base_class = base_class
        self.plugin_dirs = plugin_dirs or ["plugins"]
        self.plugins: Dict[str, Type[T]] = {}
        self.instances: Dict[str, T] = {}
    
    def discover_plugins(self) -> Dict[str, Type[T]]:
        """
        Scopre tutti i plugin disponibili nelle directory specificate.
        
        Returns:
            Dict[str, Type[T]]: Dizionario di classi plugin
        """
        for plugin_dir in self.plugin_dirs:
            if not os.path.exists(plugin_dir):
                logger.warning(f"Directory plugin non trovata: {plugin_dir}")
                continue
            
            # Aggiungi la directory dei plugin al path
            sys.path.insert(0, os.path.abspath(plugin_dir))
            
            # Cerca tutti i file Python nella directory
            for filename in os.listdir(plugin_dir):
                if filename.endswith(".py") and not filename.startswith("_"):
                    module_name = filename[:-3]
                    try:
                        # Importa il modulo
                        module = importlib.import_module(module_name)
                        
                        # Cerca tutte le classi nel modulo che estendono la classe base
                        for name, obj in inspect.getmembers(module, inspect.isclass):
                            if (issubclass(obj, self.base_class) and 
                                obj != self.base_class and 
                                hasattr(obj, 'name')):
                                # Registra il plugin
                                plugin_name = obj.name
                                self.plugins[plugin_name] = obj
                                logger.info(f"Plugin scoperto: {plugin_name} ({obj.__module__}.{obj.__name__})")
                    
                    except Exception as e:
                        logger.error(f"Errore nel caricamento del plugin {module_name}: {e}")
            
            # Rimuovi la directory dal path
            sys.path.pop(0)
        
        return self.plugins
    
    def get_plugin_class(self, name: str) -> Optional[Type[T]]:
        """
        Ottiene la classe di un plugin dal nome.
        
        Args:
            name: Nome del plugin
            
        Returns:
            Optional[Type[T]]: Classe del plugin o None se non trovato
        """
        return self.plugins.get(name)
    
    def instantiate_plugin(self, name: str, *args, **kwargs) -> Optional[T]:
        """
        Istanzia un plugin dal nome.
        
        Args:
            name: Nome del plugin
            *args: Argomenti posizionali per il costruttore
            **kwargs: Argomenti nominali per il costruttore
            
        Returns:
            Optional[T]: Istanza del plugin o None se non trovato
        """
        plugin_class = self.get_plugin_class(name)
        if not plugin_class:
            logger.error(f"Plugin non trovato: {name}")
            return None
        
        try:
            instance = plugin_class(*args, **kwargs)
            self.instances[name] = instance
            return instance
        except Exception as e:
            logger.error(f"Errore nell'istanziazione del plugin {name}: {e}")
            return None
    
    def get_plugin_instance(self, name: str) -> Optional[T]:
        """
        Ottiene un'istanza esistente di un plugin.
        
        Args:
            name: Nome del plugin
            
        Returns:
            Optional[T]: Istanza del plugin o None se non trovato
        """
        return self.instances.get(name)
    
    def get_or_create_instance(self, name: str, *args, **kwargs) -> Optional[T]:
        """
        Ottiene un'istanza esistente di un plugin o ne crea una nuova.
        
        Args:
            name: Nome del plugin
            *args: Argomenti posizionali per il costruttore
            **kwargs: Argomenti nominali per il costruttore
            
        Returns:
            Optional[T]: Istanza del plugin o None se non trovato
        """
        instance = self.get_plugin_instance(name)
        if instance:
            return instance
        
        return self.instantiate_plugin(name, *args, **kwargs)
    
    def list_available_plugins(self) -> List[Dict[str, Any]]:
        """
        Elenca tutti i plugin disponibili.
        
        Returns:
            List[Dict[str, Any]]: Elenco di informazioni sui plugin
        """
        result = []
        for name, plugin_class in self.plugins.items():
            plugin_info = {
                "name": name,
                "version": getattr(plugin_class, "version", "unknown"),
                "description": getattr(plugin_class, "description", ""),
                "dependencies": getattr(plugin_class, "dependencies", []),
                "class": f"{plugin_class.__module__}.{plugin_class.__name__}"
            }
            result.append(plugin_info)
        
        return result


# Esempi di interfacce per i plugin
class ChunkerPlugin(Plugin):
    """Interfaccia per i plugin di chunking."""
    
    @abstractmethod
    def chunk_text(self, text: str, **kwargs) -> List[Dict[str, Any]]:
        """
        Divide il testo in chunk.
        
        Args:
            text: Testo da dividere
            **kwargs: Parametri aggiuntivi
            
        Returns:
            List[Dict[str, Any]]: Lista di chunk
        """
        pass


class NERPlugin(Plugin):
    """Interfaccia per i plugin di Named Entity Recognition."""
    
    @abstractmethod
    def extract_entities(self, text: str, **kwargs) -> List[Dict[str, Any]]:
        """
        Estrae entità dal testo.
        
        Args:
            text: Testo da analizzare
            **kwargs: Parametri aggiuntivi
            
        Returns:
            List[Dict[str, Any]]: Lista di entità
        """
        pass


class RetrieverPlugin(Plugin):
    """Interfaccia per i plugin di retrieval."""
    
    @abstractmethod
    def retrieve(self, query: str, **kwargs) -> List[Dict[str, Any]]:
        """
        Recupera documenti rilevanti.
        
        Args:
            query: Query da cercare
            **kwargs: Parametri aggiuntivi
            
        Returns:
            List[Dict[str, Any]]: Lista di documenti
        """
        pass


class GeneratorPlugin(Plugin):
    """Interfaccia per i plugin di generazione."""
    
    @abstractmethod
    def generate(self, prompt: str, **kwargs) -> str:
        """
        Genera una risposta.
        
        Args:
            prompt: Prompt da utilizzare
            **kwargs: Parametri aggiuntivi
            
        Returns:
            str: Risposta generata
        """
        pass


# Esempio di utilizzo
if __name__ == "__main__":
    # Configura il logging
    logging.basicConfig(level=logging.INFO)
    
    # Crea un gestore di plugin per i chunker
    chunker_manager = PluginManager(ChunkerPlugin, ["plugins/chunkers"])
    
    # Scopri i plugin disponibili
    chunker_manager.discover_plugins()
    
    # Elenca i plugin disponibili
    plugins = chunker_manager.list_available_plugins()
    for plugin in plugins:
        print(f"{plugin['name']} v{plugin['version']}: {plugin['description']}")
    
    # Istanzia un plugin
    if plugins:
        plugin_name = plugins[0]["name"]
        chunker = chunker_manager.instantiate_plugin(plugin_name)
        if chunker:
            chunks = chunker.chunk_text("Questo è un testo di esempio.")
            print(f"Risultato: {chunks}")
