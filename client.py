"""
Synapse REST API Client for Encrypted Genomic Data Storage

This module provides a client for interacting with the Synapse REST API
(https://rest-docs.synapse.org/rest/) to store and retrieve encrypted
genomic data.

Key Features:
- Authentication and session management
- Project and folder management
- File upload/download with encryption metadata
- Access control and permissions
- Annotation support for encrypted data metadata
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List, Union
import hashlib
import json
import os
import time
from pathlib import Path
from loguru import logger

try:
    import synapseclient
    from synapseclient import Project, Folder, File, Annotations
    SYNAPSE_AVAILABLE = True
except ImportError:
    SYNAPSE_AVAILABLE = False
    logger.warning("synapseclient not available. Using mock client for demonstration.")


@dataclass
class SynapseEntity:
    """Representation of a Synapse entity."""
    entity_id: str
    name: str
    entity_type: str  # 'project', 'folder', 'file'
    parent_id: Optional[str]
    version: Optional[int] = None
    annotations: Dict[str, Any] = field(default_factory=dict)
    etag: Optional[str] = None
    created_on: Optional[str] = None
    modified_on: Optional[str] = None
    
    def to_dict(self) -> dict:
        return {
            "entityId": self.entity_id,
            "name": self.name,
            "entityType": self.entity_type,
            "parentId": self.parent_id,
            "version": self.version,
            "annotations": self.annotations,
            "etag": self.etag,
            "createdOn": self.created_on,
            "modifiedOn": self.modified_on
        }


@dataclass
class UploadResult:
    """Result of a file upload operation."""
    entity_id: str
    file_handle_id: str
    version: int
    md5: str
    content_size: int
    annotations: Dict[str, Any]
    synapse_url: str
    
    def to_dict(self) -> dict:
        return {
            "entityId": self.entity_id,
            "fileHandleId": self.file_handle_id,
            "version": self.version,
            "md5": self.md5,
            "contentSize": self.content_size,
            "annotations": self.annotations,
            "synapseUrl": self.synapse_url
        }


@dataclass
class DownloadResult:
    """Result of a file download operation."""
    local_path: str
    entity_id: str
    version: int
    md5: str
    content_size: int
    annotations: Dict[str, Any]


class SynapseGenomicClient:
    """
    Client for storing and retrieving encrypted genomic data on Synapse.
    
    This client wraps the Synapse Python client and provides specialized
    functionality for handling encrypted genomic data with proper
    metadata and access controls.
    
    Usage:
        client = SynapseGenomicClient()
        client.login(auth_token="your-token")
        
        # Upload encrypted data
        result = client.upload_encrypted_data(
            data=encrypted_bytes,
            project_id="syn12345",
            filename="sample1_encrypted.bin",
            encryption_metadata={...}
        )
    """
    
    SYNAPSE_BASE_URL = "https://www.synapse.org/#!Synapse:"
    
    def __init__(
        self,
        cache_dir: Optional[str] = None,
        silent: bool = False
    ):
        """
        Initialize the Synapse client.
        
        Args:
            cache_dir: Directory for caching downloaded files
            silent: If True, suppress logging output
        """
        self.cache_dir = cache_dir or os.path.expanduser("~/.synapse_cache")
        self.silent = silent
        self._client = None
        self._logged_in = False
        self._user_profile = None
        
        # Ensure cache directory exists
        Path(self.cache_dir).mkdir(parents=True, exist_ok=True)
        
        if not silent:
            logger.info(f"SynapseGenomicClient initialized (cache_dir={self.cache_dir})")
    
    def login(
        self,
        auth_token: Optional[str] = None,
        username: Optional[str] = None,
        api_key: Optional[str] = None
    ) -> bool:
        """
        Log in to Synapse.
        
        Args:
            auth_token: Personal access token (recommended)
            username: Synapse username (requires api_key)
            api_key: Synapse API key
            
        Returns:
            True if login successful
        """
        if SYNAPSE_AVAILABLE:
            return self._login_real(auth_token, username, api_key)
        else:
            return self._login_mock(auth_token, username, api_key)
    
    def _login_real(
        self,
        auth_token: Optional[str],
        username: Optional[str],
        api_key: Optional[str]
    ) -> bool:
        """Login using real Synapse client."""
        try:
            self._client = synapseclient.Synapse()
            
            if auth_token:
                self._client.login(authToken=auth_token, silent=self.silent)
            elif username and api_key:
                self._client.login(email=username, apiKey=api_key, silent=self.silent)
            else:
                # Try cached credentials
                self._client.login(silent=self.silent)
            
            self._user_profile = self._client.getUserProfile()
            self._logged_in = True
            
            if not self.silent:
                logger.info(f"Logged in as: {self._user_profile.get('userName', 'unknown')}")
            
            return True
            
        except Exception as e:
            logger.error(f"Login failed: {e}")
            self._logged_in = False
            return False
    
    def _login_mock(
        self,
        auth_token: Optional[str],
        username: Optional[str],
        api_key: Optional[str]
    ) -> bool:
        """Mock login for demonstration."""
        self._logged_in = True
        self._user_profile = {
            "userName": "mock_user",
            "ownerId": "mock_123456"
        }
        if not self.silent:
            logger.warning("Using MOCK Synapse client")
        return True
    
    def create_project(
        self,
        name: str,
        description: Optional[str] = None
    ) -> SynapseEntity:
        """
        Create a new Synapse project.
        
        Args:
            name: Project name
            description: Project description
            
        Returns:
            SynapseEntity representing the created project
        """
        self._ensure_logged_in()
        
        if SYNAPSE_AVAILABLE and self._client:
            return self._create_project_real(name, description)
        else:
            return self._create_project_mock(name, description)
    
    def _create_project_real(self, name: str, description: Optional[str]) -> SynapseEntity:
        """Create project using real client."""
        project = Project(name=name, description=description or "")
        project = self._client.store(project)
        
        return SynapseEntity(
            entity_id=project.id,
            name=project.name,
            entity_type="project",
            parent_id=None,
            etag=project.etag,
            created_on=str(project.createdOn) if hasattr(project, 'createdOn') else None,
            modified_on=str(project.modifiedOn) if hasattr(project, 'modifiedOn') else None
        )
    
    def _create_project_mock(self, name: str, description: Optional[str]) -> SynapseEntity:
        """Create mock project."""
        entity_id = f"syn{hash(name + str(time.time())) % 100000000}"
        return SynapseEntity(
            entity_id=entity_id,
            name=name,
            entity_type="project",
            parent_id=None,
            created_on=time.strftime("%Y-%m-%dT%H:%M:%SZ")
        )
    
    def create_folder(
        self,
        name: str,
        parent_id: str
    ) -> SynapseEntity:
        """
        Create a folder within a project or folder.
        
        Args:
            name: Folder name
            parent_id: Parent entity ID (project or folder)
            
        Returns:
            SynapseEntity representing the created folder
        """
        self._ensure_logged_in()
        
        if SYNAPSE_AVAILABLE and self._client:
            folder = Folder(name=name, parent=parent_id)
            folder = self._client.store(folder)
            
            return SynapseEntity(
                entity_id=folder.id,
                name=folder.name,
                entity_type="folder",
                parent_id=parent_id,
                etag=folder.etag
            )
        else:
            entity_id = f"syn{hash(name + parent_id) % 100000000}"
            return SynapseEntity(
                entity_id=entity_id,
                name=name,
                entity_type="folder",
                parent_id=parent_id
            )
    
    def upload_encrypted_data(
        self,
        data: bytes,
        parent_id: str,
        filename: str,
        encryption_metadata: Dict[str, Any],
        additional_annotations: Optional[Dict[str, Any]] = None
    ) -> UploadResult:
        """
        Upload encrypted genomic data to Synapse.
        
        Args:
            data: Encrypted data bytes
            parent_id: Parent entity ID (project or folder)
            filename: Name for the file
            encryption_metadata: Metadata about the encryption (params, scheme, etc.)
            additional_annotations: Additional annotations to add
            
        Returns:
            UploadResult with upload details
        """
        self._ensure_logged_in()
        
        # Write data to temporary file
        temp_path = Path(self.cache_dir) / f"temp_{filename}"
        temp_path.write_bytes(data)
        
        # Calculate MD5
        md5 = hashlib.md5(data).hexdigest()
        
        # Prepare annotations
        annotations = {
            "dataType": "encrypted_genomic",
            "encryptionScheme": encryption_metadata.get("scheme", "unknown"),
            "encrypted": True,
            "contentMD5": md5,
            "encryptionMetadata": json.dumps(encryption_metadata),
            **(additional_annotations or {})
        }
        
        try:
            if SYNAPSE_AVAILABLE and self._client:
                result = self._upload_real(temp_path, parent_id, filename, annotations)
            else:
                result = self._upload_mock(temp_path, parent_id, filename, annotations, md5)
        finally:
            # Clean up temp file
            if temp_path.exists():
                temp_path.unlink()
        
        return result
    
    def _upload_real(
        self,
        file_path: Path,
        parent_id: str,
        filename: str,
        annotations: Dict[str, Any]
    ) -> UploadResult:
        """Upload using real client."""
        file_entity = File(
            path=str(file_path),
            name=filename,
            parent=parent_id
        )
        
        # Set annotations
        file_entity.annotations = annotations
        
        # Upload
        file_entity = self._client.store(file_entity)
        
        return UploadResult(
            entity_id=file_entity.id,
            file_handle_id=file_entity._file_handle.id if hasattr(file_entity, '_file_handle') else "unknown",
            version=file_entity.versionNumber if hasattr(file_entity, 'versionNumber') else 1,
            md5=file_entity.md5 if hasattr(file_entity, 'md5') else annotations.get('contentMD5', ''),
            content_size=file_path.stat().st_size,
            annotations=annotations,
            synapse_url=f"{self.SYNAPSE_BASE_URL}{file_entity.id}"
        )
    
    def _upload_mock(
        self,
        file_path: Path,
        parent_id: str,
        filename: str,
        annotations: Dict[str, Any],
        md5: str
    ) -> UploadResult:
        """Mock upload."""
        entity_id = f"syn{hash(filename + parent_id) % 100000000}"
        
        return UploadResult(
            entity_id=entity_id,
            file_handle_id=f"fh{hash(entity_id) % 1000000}",
            version=1,
            md5=md5,
            content_size=file_path.stat().st_size,
            annotations=annotations,
            synapse_url=f"{self.SYNAPSE_BASE_URL}{entity_id}"
        )
    
    def download_encrypted_data(
        self,
        entity_id: str,
        version: Optional[int] = None,
        download_path: Optional[str] = None
    ) -> DownloadResult:
        """
        Download encrypted genomic data from Synapse.
        
        Args:
            entity_id: Synapse entity ID
            version: Specific version to download (default: latest)
            download_path: Local path to save file (default: cache dir)
            
        Returns:
            DownloadResult with downloaded file details
        """
        self._ensure_logged_in()
        
        if SYNAPSE_AVAILABLE and self._client:
            return self._download_real(entity_id, version, download_path)
        else:
            return self._download_mock(entity_id, version, download_path)
    
    def _download_real(
        self,
        entity_id: str,
        version: Optional[int],
        download_path: Optional[str]
    ) -> DownloadResult:
        """Download using real client."""
        if version:
            entity = self._client.get(entity_id, version=version, downloadLocation=download_path)
        else:
            entity = self._client.get(entity_id, downloadLocation=download_path)
        
        # Get annotations
        annotations = dict(entity.annotations) if hasattr(entity, 'annotations') else {}
        
        return DownloadResult(
            local_path=entity.path,
            entity_id=entity.id,
            version=entity.versionNumber if hasattr(entity, 'versionNumber') else 1,
            md5=entity.md5 if hasattr(entity, 'md5') else "",
            content_size=Path(entity.path).stat().st_size,
            annotations=annotations
        )
    
    def _download_mock(
        self,
        entity_id: str,
        version: Optional[int],
        download_path: Optional[str]
    ) -> DownloadResult:
        """Mock download."""
        mock_path = Path(download_path or self.cache_dir) / f"mock_{entity_id}.bin"
        
        # Create a mock file if it doesn't exist
        if not mock_path.exists():
            mock_path.write_bytes(b"mock_encrypted_data")
        
        return DownloadResult(
            local_path=str(mock_path),
            entity_id=entity_id,
            version=version or 1,
            md5=hashlib.md5(mock_path.read_bytes()).hexdigest(),
            content_size=mock_path.stat().st_size,
            annotations={"dataType": "encrypted_genomic", "mock": True}
        )
    
    def get_entity(self, entity_id: str) -> SynapseEntity:
        """
        Get entity metadata by ID.
        
        Args:
            entity_id: Synapse entity ID
            
        Returns:
            SynapseEntity with metadata
        """
        self._ensure_logged_in()
        
        if SYNAPSE_AVAILABLE and self._client:
            entity = self._client.get(entity_id, downloadFile=False)
            
            entity_type = "unknown"
            if hasattr(entity, 'concreteType'):
                if 'Project' in entity.concreteType:
                    entity_type = "project"
                elif 'Folder' in entity.concreteType:
                    entity_type = "folder"
                elif 'File' in entity.concreteType:
                    entity_type = "file"
            
            return SynapseEntity(
                entity_id=entity.id,
                name=entity.name,
                entity_type=entity_type,
                parent_id=entity.parentId if hasattr(entity, 'parentId') else None,
                version=entity.versionNumber if hasattr(entity, 'versionNumber') else None,
                annotations=dict(entity.annotations) if hasattr(entity, 'annotations') else {},
                etag=entity.etag if hasattr(entity, 'etag') else None
            )
        else:
            return SynapseEntity(
                entity_id=entity_id,
                name=f"mock_{entity_id}",
                entity_type="file",
                parent_id="syn000000"
            )
    
    def set_annotations(
        self,
        entity_id: str,
        annotations: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Set annotations on an entity.
        
        Args:
            entity_id: Synapse entity ID
            annotations: Dictionary of annotations
            
        Returns:
            Updated annotations
        """
        self._ensure_logged_in()
        
        if SYNAPSE_AVAILABLE and self._client:
            entity = self._client.get(entity_id, downloadFile=False)
            entity.annotations = annotations
            entity = self._client.store(entity)
            return dict(entity.annotations)
        else:
            return annotations
    
    def get_children(
        self,
        parent_id: str,
        include_types: Optional[List[str]] = None
    ) -> List[SynapseEntity]:
        """
        Get children of a container (project or folder).
        
        Args:
            parent_id: Parent entity ID
            include_types: List of types to include ('file', 'folder')
            
        Returns:
            List of child entities
        """
        self._ensure_logged_in()
        
        if SYNAPSE_AVAILABLE and self._client:
            children = self._client.getChildren(
                parent_id,
                includeTypes=include_types or ['file', 'folder']
            )
            
            results = []
            for child in children:
                results.append(SynapseEntity(
                    entity_id=child['id'],
                    name=child['name'],
                    entity_type=child['type'].lower().replace('org.sagebionetworks.repo.model.', ''),
                    parent_id=parent_id,
                    version=child.get('versionNumber')
                ))
            
            return results
        else:
            # Return empty list for mock
            return []
    
    def delete_entity(self, entity_id: str) -> bool:
        """
        Delete an entity (move to trash).
        
        Args:
            entity_id: Entity to delete
            
        Returns:
            True if successful
        """
        self._ensure_logged_in()
        
        if SYNAPSE_AVAILABLE and self._client:
            try:
                self._client.delete(entity_id)
                return True
            except Exception as e:
                logger.error(f"Delete failed: {e}")
                return False
        else:
            return True
    
    def _ensure_logged_in(self):
        """Ensure the client is logged in."""
        if not self._logged_in:
            raise RuntimeError("Not logged in. Call login() first.")
    
    @property
    def user_profile(self) -> Optional[Dict[str, Any]]:
        """Get the current user profile."""
        return self._user_profile
    
    @property
    def is_logged_in(self) -> bool:
        """Check if currently logged in."""
        return self._logged_in


class SynapseAccessControl:
    """
    Access control management for Synapse entities.
    
    Provides methods for managing permissions on encrypted genomic data.
    """
    
    # Standard Synapse access types
    ACCESS_TYPES = [
        'READ',
        'DOWNLOAD',
        'UPDATE',
        'DELETE',
        'CREATE',
        'CHANGE_PERMISSIONS',
        'CHANGE_SETTINGS',
        'MODERATE'
    ]
    
    def __init__(self, client: SynapseGenomicClient):
        """
        Initialize access control manager.
        
        Args:
            client: Authenticated SynapseGenomicClient
        """
        self.client = client
    
    def get_acl(self, entity_id: str) -> Dict[str, Any]:
        """
        Get Access Control List for an entity.
        
        Args:
            entity_id: Entity ID
            
        Returns:
            ACL dictionary
        """
        if SYNAPSE_AVAILABLE and self.client._client:
            acl = self.client._client._getACL(entity_id)
            return acl
        else:
            return {
                "id": entity_id,
                "resourceAccess": []
            }
    
    def grant_access(
        self,
        entity_id: str,
        principal_id: str,
        access_types: List[str]
    ) -> bool:
        """
        Grant access to a user or team.
        
        Args:
            entity_id: Entity to grant access to
            principal_id: User or team ID
            access_types: List of access types to grant
            
        Returns:
            True if successful
        """
        # Validate access types
        for at in access_types:
            if at not in self.ACCESS_TYPES:
                raise ValueError(f"Invalid access type: {at}")
        
        if SYNAPSE_AVAILABLE and self.client._client:
            try:
                # Get current ACL
                acl = self.client._client._getACL(entity_id)
                
                # Add or update principal access
                resource_access = acl.get('resourceAccess', [])
                
                # Find existing entry or create new
                existing = None
                for ra in resource_access:
                    if str(ra.get('principalId')) == str(principal_id):
                        existing = ra
                        break
                
                if existing:
                    existing['accessType'] = list(set(existing.get('accessType', []) + access_types))
                else:
                    resource_access.append({
                        'principalId': int(principal_id),
                        'accessType': access_types
                    })
                
                acl['resourceAccess'] = resource_access
                self.client._client._storeACL(entity_id, acl)
                
                return True
            except Exception as e:
                logger.error(f"Grant access failed: {e}")
                return False
        else:
            return True
    
    def revoke_access(
        self,
        entity_id: str,
        principal_id: str
    ) -> bool:
        """
        Revoke all access for a user or team.
        
        Args:
            entity_id: Entity ID
            principal_id: User or team ID
            
        Returns:
            True if successful
        """
        if SYNAPSE_AVAILABLE and self.client._client:
            try:
                acl = self.client._client._getACL(entity_id)
                
                resource_access = acl.get('resourceAccess', [])
                acl['resourceAccess'] = [
                    ra for ra in resource_access
                    if str(ra.get('principalId')) != str(principal_id)
                ]
                
                self.client._client._storeACL(entity_id, acl)
                return True
            except Exception as e:
                logger.error(f"Revoke access failed: {e}")
                return False
        else:
            return True
