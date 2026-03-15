#!/usr/bin/env python3
"""
Floorfy Virtual Tour Offline Downloader
Downloads Floorfy virtual tours and creates self-contained offline HTML viewers using Pannellum.
"""

import sys
import argparse
import base64
import json
import re
import os
import shutil
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from urllib.parse import urlparse

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("Error: Required packages not installed.")
    print("Please run: pip install -r requirements.txt")
    sys.exit(1)


class FloorFyDownloader:
    """Downloads Floorfy virtual tour assets."""

    USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36"

    def __init__(
        self,
        url: str,
        format_type: str = "equi",
        include_music: bool = True,
        include_branding: bool = True,
        verbose: bool = False,
    ):
        self.url = url
        self.format_type = format_type
        self.include_music = include_music
        self.include_branding = include_branding
        self.verbose = verbose
        self.tour_id = None
        self.base_url = None
        self.config = None
        self.images = {}
        self.music = None
        self.branding = None

    def log(self, message: str, prefix: str = "✓"):
        """Print log message."""
        print(f"{prefix} {message}")

    def validate_url(self) -> bool:
        """Validate and parse Floorfy tour URL."""
        if "floorfy.com" not in self.url or "tour/" not in self.url:
            return False

        # Extract tour ID
        match = re.search(r"tour/(\d+)", self.url)
        if not match:
            return False

        self.tour_id = match.group(1)
        self.url = f"https://floorfy.com/tour/{self.tour_id}"
        return True

    def fetch_tour_page(self) -> str:
        """Fetch the tour HTML page."""
        self.log(f"Fetching tour page...", "→")
        headers = {
            "User-Agent": self.USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }

        response = requests.get(self.url, headers=headers, timeout=30)
        response.raise_for_status()

        self.log(f"Downloaded tour page ({len(response.content) // 1024} KB)")
        return response.text

    def extract_config_path(self, html: str) -> str:
        """Extract config.json path from HTML."""
        self.log("Extracting configuration...", "→")

        soup = BeautifulSoup(html, "lxml")
        config_input = soup.find("input", {"id": "configpath"})

        if not config_input or not config_input.get("value"):
            raise ValueError("Could not find config.json path in tour page")

        config_path = config_input["value"]
        # Remove leading slash if present
        config_path = config_path.lstrip("/")

        config_url = f"https://cdn.floorfy.com/{config_path}"
        self.log(f"Found config: {config_path}")

        # Extract base URL for images (remove query string and config.json)
        base_path = config_path.split("?")[0].replace("config.json", "")
        self.base_url = f"https://cdn.floorfy.com/{base_path}"

        return config_url

    def download_config(self, config_url: str) -> dict:
        """Download and parse config.json."""
        self.log("Downloading configuration...", "→")

        headers = {"User-Agent": self.USER_AGENT}
        response = requests.get(config_url, headers=headers, timeout=30)
        response.raise_for_status()

        config = response.json()
        self.log(f"Config downloaded ({len(response.content) // 1024} KB)")

        return config

    def parse_scenes(self, config: dict) -> List[dict]:
        """Parse scenes from configuration."""
        scenes_dict = config.get("scenes", {})
        if not scenes_dict:
            raise ValueError("No scenes found in configuration")

        # Convert dict to list of scene objects
        scenes = list(scenes_dict.values())
        self.log(f"Found {len(scenes)} scenes")
        return scenes

    def download_image(self, url: str, description: str) -> Optional[bytes]:
        """Download a single image."""
        try:
            headers = {"User-Agent": self.USER_AGENT}
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()

            if self.verbose:
                self.log(
                    f"  Downloaded {description} ({len(response.content) // 1024} KB)",
                    "  →",
                )

            return response.content
        except Exception as e:
            self.log(f"  Failed to download {description}: {e}", "  ✗")
            return None

    def download_equirectangular(self, scene_id: str) -> Optional[bytes]:
        """Download equirectangular image for a scene."""
        # Try both .jpg and .jpeg extensions
        for ext in [".jpg", ".jpeg"]:
            url = f"{self.base_url}{scene_id}{ext}"
            image = self.download_image(url, f"equirectangular {scene_id}")
            if image:
                return image
        return None

    def download_skybox(self, scene_id: str) -> Optional[Dict[str, bytes]]:
        """Download skybox (6 cube faces) for a scene."""
        faces = ["f", "b", "l", "r", "u", "d"]
        skybox = {}

        for face in faces:
            url = f"{self.base_url}{scene_id}/fallback/{face}.jpg"
            image = self.download_image(url, f"skybox {scene_id}/{face}")
            if image:
                skybox[face] = image

        return skybox if len(skybox) == 6 else None

    def download_images(self, scenes: List[dict]) -> dict:
        """Download all images based on format type."""
        self.log(f"Downloading images ({self.format_type} format)...", "→")
        images = {}

        for i, scene in enumerate(scenes, 1):
            scene_id = (
                scene.get("panorama", "").replace(".jpg", "").replace(".jpeg", "")
            )
            if not scene_id:
                continue

            print(f"  [{i}/{len(scenes)}] {scene_id}")

            if self.format_type in ["equi", "both"]:
                equi = self.download_equirectangular(scene_id)
                if equi:
                    if scene_id not in images:
                        images[scene_id] = {}
                    images[scene_id]["equi"] = equi

            if self.format_type in ["skybox", "both"]:
                skybox = self.download_skybox(scene_id)
                if skybox:
                    if scene_id not in images:
                        images[scene_id] = {}
                    images[scene_id]["skybox"] = skybox

        total_size = sum(
            len(img.get("equi", b""))
            + sum(len(f) for f in img.get("skybox", {}).values())
            for img in images.values()
        )
        self.log(
            f"Downloaded {len(images)} scene images ({total_size / 1024 / 1024:.1f} MB)"
        )

        return images

    def download_music(self, config: dict) -> Optional[bytes]:
        """Download background music if present."""
        if not self.include_music:
            return None

        music_url = config.get("settings", {}).get("backgroundMusic")
        if not music_url:
            return None

        self.log("Downloading background music...", "→")
        try:
            headers = {"User-Agent": self.USER_AGENT}
            response = requests.get(music_url, headers=headers, timeout=60)
            response.raise_for_status()
            self.log(f"Music downloaded ({len(response.content) // 1024} KB)")
            return response.content
        except Exception as e:
            self.log(f"Failed to download music: {e}", "✗")
            return None

    def download_branding(self, html: str) -> Optional[bytes]:
        """Download branding logo if present."""
        if not self.include_branding:
            return None

        soup = BeautifulSoup(html, "lxml")
        logo_img = soup.find("img", {"class": "viewer-presented-logo"})

        if not logo_img or not logo_img.get("src"):
            return None

        logo_url = logo_img["src"]
        if not logo_url.startswith("http"):
            logo_url = f"https://prod.hw-ff-cdn.com{logo_url}"

        self.log("Downloading branding logo...", "→")
        try:
            headers = {"User-Agent": self.USER_AGENT}
            response = requests.get(logo_url, headers=headers, timeout=30)
            response.raise_for_status()
            self.log(f"Logo downloaded ({len(response.content) // 1024} KB)")
            return response.content
        except Exception as e:
            self.log(f"Failed to download logo: {e}", "✗")
            return None

    def download_all(self) -> Tuple[dict, dict, Optional[bytes], Optional[bytes]]:
        """Download all tour assets."""
        # Validate URL
        if not self.validate_url():
            raise ValueError("Invalid Floorfy tour URL")

        self.log(f"Tour ID: {self.tour_id}")

        # Fetch tour page
        html = self.fetch_tour_page()

        # Extract and download config
        config_url = self.extract_config_path(html)
        self.config = self.download_config(config_url)

        # Parse scenes
        scenes = self.parse_scenes(self.config)

        # Download images
        self.images = self.download_images(scenes)

        # Download optional assets
        self.music = self.download_music(self.config)
        self.branding = self.download_branding(html)

        return self.config, self.images, self.music, self.branding


class PannellumConverter:
    """Converts Floorfy configuration to Pannellum format."""

    def __init__(
        self, floorfy_config: dict, format_type: str = "equi", verbose: bool = False
    ):
        self.floorfy_config = floorfy_config
        self.format_type = format_type
        self.verbose = verbose

    def log(self, message: str, prefix: str = "✓"):
        """Print log message."""
        print(f"{prefix} {message}")

    def convert_config(self, images_base64: dict) -> dict:
        """Convert Floorfy config to Pannellum format."""
        self.log("Converting configuration...", "→")

        scenes_dict = self.floorfy_config.get("scenes", {})
        if not scenes_dict:
            raise ValueError("No scenes found in configuration")

        # Convert dict to list
        scenes = list(scenes_dict.values())

        # Build Pannellum config
        pannellum_config = {
            "default": {
                "firstScene": scenes[0]["id"],
                "autoLoad": True,
                "sceneFadeDuration": 1000,
                "author": self.floorfy_config.get("author", ""),
                "title": self.floorfy_config.get("title", ""),
            },
            "scenes": {},
        }

        # Convert each scene
        for scene in scenes:
            scene_id = scene["id"]
            panorama_id = (
                scene.get("panorama", scene_id).replace(".jpg", "").replace(".jpeg", "")
            )

            # Get image data
            if panorama_id not in images_base64:
                continue

            # Determine which format to use
            scene_data = self.map_scene(scene, images_base64[panorama_id])
            if scene_data:
                pannellum_config["scenes"][scene_id] = scene_data

        self.log(f"Mapped {len(pannellum_config['scenes'])} scenes")

        # Count hotspots
        total_hotspots = sum(
            len(scene.get("hotSpots", []))
            for scene in pannellum_config["scenes"].values()
        )
        self.log(f"Converted {total_hotspots} hotspots")

        return pannellum_config

    def convert_config_external(self, file_paths: dict) -> dict:
        """Convert Floorfy config to Pannellum format with external file paths."""
        self.log("Converting configuration for external assets...", "→")

        scenes_dict = self.floorfy_config.get("scenes", {})
        if not scenes_dict:
            raise ValueError("No scenes found in configuration")

        # Convert dict to list
        scenes = list(scenes_dict.values())

        # Build Pannellum config
        pannellum_config = {
            "default": {
                "firstScene": scenes[0]["id"],
                "autoLoad": True,
                "sceneFadeDuration": 1000,
                "author": self.floorfy_config.get("author", ""),
                "title": self.floorfy_config.get("title", ""),
            },
            "scenes": {},
        }

        # Convert each scene
        for scene in scenes:
            scene_id = scene["id"]
            panorama_id = (
                scene.get("panorama", scene_id).replace(".jpg", "").replace(".jpeg", "")
            )

            # Get file paths
            if panorama_id not in file_paths:
                continue

            # Map scene with external paths
            scene_data = self.map_scene_external(scene, file_paths[panorama_id])
            if scene_data:
                pannellum_config["scenes"][scene_id] = scene_data

        self.log(f"Mapped {len(pannellum_config['scenes'])} scenes")

        # Count hotspots
        total_hotspots = sum(
            len(scene.get("hotSpots", []))
            for scene in pannellum_config["scenes"].values()
        )
        self.log(f"Converted {total_hotspots} hotspots")

        return pannellum_config

    def format_scene_title(self, title: str) -> str:
        """Format scene title from 'scene.kitchen' to 'Kitchen'."""
        if not title:
            return ""

        # If title starts with "scene.", extract the room type
        if title.startswith("scene."):
            room_type = title[6:]  # Remove "scene." prefix

            # Common room type translations
            translations = {
                "kitchen": "Kitchen",
                "corridor": "Hallway",
                "livingroom": "Living Room",
                "bedroom": "Bedroom",
                "bathroom": "Bathroom",
                "diningroom": "Dining Room",
                "garage": "Garage",
                "garden": "Garden",
                "balcony": "Balcony",
                "terrace": "Terrace",
                "entrance": "Entrance",
                "hall": "Hall",
                "office": "Office",
                "studio": "Studio",
                "laundry": "Laundry",
                "storage": "Storage",
                "attic": "Attic",
                "basement": "Basement",
                "lobby": "Lobby",
                "staircase": "Staircase",
            }

            # Return translation or capitalize the room type
            return translations.get(room_type, room_type.capitalize())

        return title

    def map_scene(self, scene: dict, image_data: dict) -> Optional[dict]:
        """Map a single Floorfy scene to Pannellum format."""
        scene_config = {}

        # Determine panorama type and data
        if self.format_type == "equi" and "equi" in image_data:
            scene_config["type"] = "equirectangular"
            scene_config["panorama"] = image_data["equi"]
        elif self.format_type == "skybox" and "skybox" in image_data:
            scene_config["type"] = "cubemap"
            scene_config["cubeMap"] = [
                image_data["skybox"]["r"],  # Right
                image_data["skybox"]["l"],  # Left
                image_data["skybox"]["u"],  # Up
                image_data["skybox"]["d"],  # Down
                image_data["skybox"]["f"],  # Front
                image_data["skybox"]["b"],  # Back
            ]
        elif "equi" in image_data:
            # Fallback to equi if available
            scene_config["type"] = "equirectangular"
            scene_config["panorama"] = image_data["equi"]
        else:
            return None

        # Set camera parameters
        scene_config["pitch"] = scene.get("pitch", 0)
        scene_config["yaw"] = scene.get("yaw", 0)
        scene_config["hfov"] = scene.get("hfov", 100)

        # Format and preserve title
        if "title" in scene:
            scene_config["title"] = self.format_scene_title(scene["title"])

        # Convert hotspots
        hotspots = self.convert_hotspots(scene.get("hotSpots", []))
        if hotspots:
            scene_config["hotSpots"] = hotspots

        return scene_config

    def map_scene_external(self, scene: dict, file_paths: dict) -> Optional[dict]:
        """Map a single Floorfy scene to Pannellum format using external file paths."""
        scene_config = {}

        # Determine panorama type and path
        if self.format_type == "equi" and "equi" in file_paths:
            scene_config["type"] = "equirectangular"
            scene_config["panorama"] = file_paths["equi"]
        elif self.format_type == "skybox" and "skybox" in file_paths:
            scene_config["type"] = "cubemap"
            skybox = file_paths["skybox"]
            scene_config["cubeMap"] = [
                skybox["r"],  # Right
                skybox["l"],  # Left
                skybox["u"],  # Up
                skybox["d"],  # Down
                skybox["f"],  # Front
                skybox["b"],  # Back
            ]
        elif "equi" in file_paths:
            # Fallback to equi if available
            scene_config["type"] = "equirectangular"
            scene_config["panorama"] = file_paths["equi"]
        else:
            return None

        # Set camera parameters
        scene_config["pitch"] = scene.get("pitch", 0)
        scene_config["yaw"] = scene.get("yaw", 0)
        scene_config["hfov"] = scene.get("hfov", 100)

        # Format and preserve title
        if "title" in scene:
            scene_config["title"] = self.format_scene_title(scene["title"])

        # Convert hotspots
        hotspots = self.convert_hotspots(scene.get("hotSpots", []))
        if hotspots:
            scene_config["hotSpots"] = hotspots

        return scene_config

    def convert_hotspots(self, floorfy_hotspots: List[dict]) -> List[dict]:
        """Convert Floorfy hotspots to Pannellum format."""
        pannellum_hotspots = []

        for hotspot in floorfy_hotspots:
            hs_type = hotspot.get("type", "")

            if hs_type in ["scene", "viewpoint"]:
                # Navigation hotspot
                hotspot_text = hotspot.get("text", "Go to scene")
                pannellum_hs = {
                    "pitch": hotspot.get("pitch", 0),
                    "yaw": hotspot.get("yaw", 0),
                    "type": "scene",
                    "text": self.format_scene_title(hotspot_text),
                    "sceneId": hotspot.get("sceneId", ""),
                }
                pannellum_hotspots.append(pannellum_hs)

            elif hs_type == "info":
                # Info hotspot
                hotspot_text = hotspot.get("text", "")
                pannellum_hs = {
                    "pitch": hotspot.get("pitch", 0),
                    "yaw": hotspot.get("yaw", 0),
                    "type": "info",
                    "text": self.format_scene_title(hotspot_text),
                }
                pannellum_hotspots.append(pannellum_hs)

        return pannellum_hotspots


class OfflineHTMLBuilder:
    """Builds self-contained offline HTML with embedded Pannellum viewer."""

    PANNELLUM_VERSION = "2.5.7"
    PANNELLUM_JS_URL = (
        f"https://cdn.jsdelivr.net/npm/pannellum@{PANNELLUM_VERSION}/build/pannellum.js"
    )
    PANNELLUM_CSS_URL = f"https://cdn.jsdelivr.net/npm/pannellum@{PANNELLUM_VERSION}/build/pannellum.css"

    def __init__(
        self,
        config: dict,
        images: dict,
        music: Optional[bytes] = None,
        branding: Optional[bytes] = None,
        verbose: bool = False,
    ):
        self.config = config
        self.images = images
        self.music = music
        self.branding = branding
        self.verbose = verbose
        self.pannellum_js = None
        self.pannellum_css = None

    def log(self, message: str, prefix: str = "✓"):
        """Print log message."""
        print(f"{prefix} {message}")

    def fetch_pannellum_assets(self) -> Tuple[str, str]:
        """Download Pannellum JS and CSS."""
        self.log("Downloading Pannellum assets...", "→")

        try:
            # Download JS
            response = requests.get(self.PANNELLUM_JS_URL, timeout=30)
            response.raise_for_status()
            pannellum_js = response.text
            self.log(f"Pannellum JS downloaded ({len(pannellum_js) // 1024} KB)")

            # Download CSS
            response = requests.get(self.PANNELLUM_CSS_URL, timeout=30)
            response.raise_for_status()
            pannellum_css = response.text
            self.log(f"Pannellum CSS downloaded ({len(pannellum_css) // 1024} KB)")

            return pannellum_js, pannellum_css

        except Exception as e:
            raise Exception(f"Failed to download Pannellum assets: {e}")

    def encode_image_base64(self, image_bytes: bytes) -> str:
        """Encode image bytes to Base64 data URI."""
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        return f"data:image/jpeg;base64,{b64}"

    def encode_all_images(self) -> dict:
        """Encode all images to Base64."""
        self.log("Encoding images to Base64...", "→")
        encoded = {}

        for scene_id, formats in self.images.items():
            encoded[scene_id] = {}

            if "equi" in formats:
                encoded[scene_id]["equi"] = self.encode_image_base64(formats["equi"])

            if "skybox" in formats:
                encoded[scene_id]["skybox"] = {
                    face: self.encode_image_base64(img)
                    for face, img in formats["skybox"].items()
                }

        self.log(f"Encoded {len(encoded)} scenes")
        return encoded

    def build_html(self, pannellum_config: dict, title: str = "Virtual Tour") -> str:
        """Build complete HTML with embedded assets."""
        self.log("Building HTML...", "→")

        # Fetch Pannellum assets
        self.pannellum_js, self.pannellum_css = self.fetch_pannellum_assets()

        # Build HTML template
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
{self.pannellum_css}

/* Custom styles */
body {{
    margin: 0;
    padding: 0;
    overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
}}

#panorama {{
    width: 100vw;
    height: 100vh;
}}

.pnlm-about-msg {{
    display: none !important;
}}

/* Scene navigation bar */
#scene-nav {{
    position: fixed;
    bottom: 0;
    left: 0;
    right: 0;
    height: 120px;
    background: rgba(0, 0, 0, 0.85);
    backdrop-filter: blur(10px);
    z-index: 1000;
    display: flex;
    align-items: center;
    padding: 10px 20px;
    box-shadow: 0 -2px 10px rgba(0,0,0,0.3);
}}

#scene-nav-scroll {{
    display: flex;
    gap: 15px;
    overflow-x: auto;
    overflow-y: hidden;
    scroll-behavior: smooth;
    padding: 5px 0;
    flex: 1;
}}

#scene-nav-scroll::-webkit-scrollbar {{
    height: 8px;
}}

#scene-nav-scroll::-webkit-scrollbar-track {{
    background: rgba(255,255,255,0.1);
    border-radius: 4px;
}}

#scene-nav-scroll::-webkit-scrollbar-thumb {{
    background: rgba(255,255,255,0.3);
    border-radius: 4px;
}}

#scene-nav-scroll::-webkit-scrollbar-thumb:hover {{
    background: rgba(255,255,255,0.5);
}}

.scene-nav-item {{
    flex-shrink: 0;
    width: 120px;
    cursor: pointer;
    transition: transform 0.2s, opacity 0.2s;
    opacity: 0.7;
}}

.scene-nav-item:hover {{
    opacity: 1;
    transform: translateY(-5px);
}}

.scene-nav-item.active {{
    opacity: 1;
    box-shadow: 0 0 0 3px #4CAF50;
    border-radius: 8px;
}}

.scene-nav-thumb {{
    width: 120px;
    height: 80px;
    object-fit: cover;
    border-radius: 8px;
    border: 2px solid rgba(255,255,255,0.3);
    background: #333;
}}

.scene-nav-title {{
    color: white;
    font-size: 12px;
    text-align: center;
    margin-top: 5px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    padding: 0 5px;
}}
    </style>
</head>
<body>
    <div id="panorama"></div>
    <div id="scene-nav">
        <div id="scene-nav-scroll"></div>
    </div>
    
    <script>
{self.pannellum_js}

// Configuration
var config = {json.dumps(pannellum_config, indent=2)};

// Global viewer instance
var viewer;

// Function to format scene title from "scene.kitchen" to "Kitchen"
function formatSceneTitle(title) {{
    if (!title) return '';
    
    // If title starts with "scene.", extract the room type
    if (title.startsWith('scene.')) {{
        const roomType = title.substring(6); // Remove "scene." prefix
        
        // Common room type translations
        const translations = {{
            'kitchen': 'Kitchen',
            'corridor': 'Hallway',
            'livingroom': 'Living Room',
            'bedroom': 'Bedroom',
            'bathroom': 'Bathroom',
            'diningroom': 'Dining Room',
            'garage': 'Garage',
            'garden': 'Garden',
            'balcony': 'Balcony',
            'terrace': 'Terrace',
            'entrance': 'Entrance',
            'hall': 'Hall',
            'office': 'Office',
            'studio': 'Studio',
            'laundry': 'Laundry',
            'storage': 'Storage',
            'attic': 'Attic',
            'basement': 'Basement',
            'lobby': 'Lobby',
            'staircase': 'Staircase'
        }};
        
        // Return translation or capitalize the room type
        return translations[roomType] || roomType.charAt(0).toUpperCase() + roomType.slice(1);
    }}
    
    return title;
}}

// Function to get thumbnail for a scene
function getSceneThumbnail(sceneId, scene) {{
    if (scene.type === 'cubemap' && scene.cubeMap && scene.cubeMap.length >= 5) {{
        // Use front face (index 4) for skybox
        return scene.cubeMap[4];
    }} else if (scene.type === 'equirectangular' && scene.panorama) {{
        // Use equirectangular image
        return scene.panorama;
    }}
    return null;
}}

// Function to populate scene navigation
function populateSceneNav() {{
    const navScroll = document.getElementById('scene-nav-scroll');
    const scenes = config.scenes || {{}};
    const defaultScene = config.default?.firstScene;
    
    for (const sceneId in scenes) {{
        const scene = scenes[sceneId];
        const thumbnail = getSceneThumbnail(sceneId, scene);
        
        if (!thumbnail) continue;
        
        // Create navigation item
        const navItem = document.createElement('div');
        navItem.className = 'scene-nav-item';
        navItem.dataset.sceneId = sceneId;
        
        // Add active class to default scene
        if (sceneId === defaultScene) {{
            navItem.classList.add('active');
        }}
        
        // Create thumbnail image
        const img = document.createElement('img');
        img.className = 'scene-nav-thumb';
        img.src = thumbnail;
        const formattedTitle = formatSceneTitle(scene.title || sceneId);
        img.alt = formattedTitle;
        
        // Create title
        const title = document.createElement('div');
        title.className = 'scene-nav-title';
        title.textContent = formattedTitle;
        
        // Assemble item
        navItem.appendChild(img);
        navItem.appendChild(title);
        
        // Add click handler
        navItem.addEventListener('click', function() {{
            // Update active state
            document.querySelectorAll('.scene-nav-item').forEach(item => {{
                item.classList.remove('active');
            }});
            navItem.classList.add('active');
            
            // Load scene
            if (viewer) {{
                viewer.loadScene(sceneId);
            }}
        }});
        
        navScroll.appendChild(navItem);
    }}
}}

// Initialize viewer
document.addEventListener('DOMContentLoaded', function() {{
    viewer = pannellum.viewer('panorama', config);
    
    // Populate scene navigation
    populateSceneNav();
    
    // Update active scene when scene changes
    viewer.on('scenechange', function(sceneId) {{
        document.querySelectorAll('.scene-nav-item').forEach(item => {{
            if (item.dataset.sceneId === sceneId) {{
                item.classList.add('active');
            }} else {{
                item.classList.remove('active');
            }}
        }});
    }});
}});
    </script>
</body>
</html>"""

        return html

    def build_html_external(
        self, pannellum_config: dict, title: str = "Virtual Tour"
    ) -> str:
        """Build HTML with external asset references instead of embedded data."""
        self.log("Building HTML with external assets...", "→")

        # Fetch Pannellum assets
        self.pannellum_js, self.pannellum_css = self.fetch_pannellum_assets()

        # Build HTML template with XMLHttpRequest for local file loading
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
{self.pannellum_css}

/* Custom styles */
body {{
    margin: 0;
    padding: 0;
    overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
}}

#panorama {{
    width: 100vw;
    height: 100vh;
}}

.pnlm-about-msg {{
    display: none !important;
}}

#loading {{
    position: fixed;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    text-align: center;
    font-size: 18px;
    color: #333;
    background: rgba(255,255,255,0.9);
    padding: 20px;
    border-radius: 8px;
    z-index: 2000;
}}

#error {{
    position: fixed;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    text-align: center;
    max-width: 600px;
    background: #fff;
    padding: 30px;
    border-radius: 8px;
    border: 2px solid #e74c3c;
    display: none;
    z-index: 2000;
}}

#error h2 {{
    color: #e74c3c;
    margin-top: 0;
}}

#error code {{
    background: #f5f5f5;
    padding: 10px;
    display: block;
    margin: 10px 0;
    border-radius: 4px;
    font-size: 12px;
}}

/* Scene navigation bar */
#scene-nav {{
    position: fixed;
    bottom: 0;
    left: 0;
    right: 0;
    height: 120px;
    background: rgba(0, 0, 0, 0.85);
    backdrop-filter: blur(10px);
    z-index: 1000;
    display: none;
    align-items: center;
    padding: 10px 20px;
    box-shadow: 0 -2px 10px rgba(0,0,0,0.3);
}}

#scene-nav.loaded {{
    display: flex;
}}

#scene-nav-scroll {{
    display: flex;
    gap: 15px;
    overflow-x: auto;
    overflow-y: hidden;
    scroll-behavior: smooth;
    padding: 5px 0;
    flex: 1;
}}

#scene-nav-scroll::-webkit-scrollbar {{
    height: 8px;
}}

#scene-nav-scroll::-webkit-scrollbar-track {{
    background: rgba(255,255,255,0.1);
    border-radius: 4px;
}}

#scene-nav-scroll::-webkit-scrollbar-thumb {{
    background: rgba(255,255,255,0.3);
    border-radius: 4px;
}}

#scene-nav-scroll::-webkit-scrollbar-thumb:hover {{
    background: rgba(255,255,255,0.5);
}}

.scene-nav-item {{
    flex-shrink: 0;
    width: 120px;
    cursor: pointer;
    transition: transform 0.2s, opacity 0.2s;
    opacity: 0.7;
}}

.scene-nav-item:hover {{
    opacity: 1;
    transform: translateY(-5px);
}}

.scene-nav-item.active {{
    opacity: 1;
    box-shadow: 0 0 0 3px #4CAF50;
    border-radius: 8px;
}}

.scene-nav-thumb {{
    width: 120px;
    height: 80px;
    object-fit: cover;
    border-radius: 8px;
    border: 2px solid rgba(255,255,255,0.3);
    background: #333;
}}

.scene-nav-title {{
    color: white;
    font-size: 12px;
    text-align: center;
    margin-top: 5px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    padding: 0 5px;
}}
    </style>
</head>
<body>
    <div id="loading">Loading panoramas...</div>
    <div id="error">
        <h2>Unable to Load Local Files</h2>
        <p>Due to browser security restrictions, this HTML file cannot load local images directly.</p>
        <p><strong>Solution:</strong> Start a local web server in this directory:</p>
        <code>python3 -m http.server 8000</code>
        <p>Then open: <code>http://localhost:8000/{title.replace(" ", "_").lower()}.html</code></p>
        <p>Or use Chrome/Edge with the flag:<br><code>--allow-file-access-from-files</code></p>
    </div>
    <div id="panorama" style="display:none;"></div>
    <div id="scene-nav">
        <div id="scene-nav-scroll"></div>
    </div>
    
    <script>
{self.pannellum_js}

// Configuration
var config = {json.dumps(pannellum_config, indent=2)};

// Global viewer instance
var viewer;

// Function to load image as base64 data URL using XMLHttpRequest
function loadImageAsDataURL(path) {{
    return new Promise((resolve, reject) => {{
        var xhr = new XMLHttpRequest();
        xhr.open('GET', path, true);
        xhr.responseType = 'blob';
        
        xhr.onload = function() {{
            if (this.status === 200 || this.status === 0) {{
                var reader = new FileReader();
                reader.onloadend = function() {{
                    resolve(reader.result);
                }};
                reader.onerror = reject;
                reader.readAsDataURL(xhr.response);
            }} else {{
                reject(new Error('HTTP ' + this.status));
            }}
        }};
        
        xhr.onerror = function() {{
            reject(new Error('Network error'));
        }};
        
        xhr.send();
    }});
}}

// Function to load all images in config
async function loadAllImages() {{
    const scenes = config.scenes;
    let hasError = false;
    
    try {{
        for (const sceneId in scenes) {{
            const scene = scenes[sceneId];
            
            if (scene.type === 'equirectangular' && scene.panorama) {{
                // Load equirectangular image
                scene.panorama = await loadImageAsDataURL(scene.panorama);
            }} else if (scene.type === 'cubemap' && scene.cubeMap) {{
                // Load cubemap faces
                const newCubeMap = [];
                for (const face of scene.cubeMap) {{
                    const dataUrl = await loadImageAsDataURL(face);
                    newCubeMap.push(dataUrl);
                }}
                scene.cubeMap = newCubeMap;
            }}
        }}
    }} catch (error) {{
        console.error('Failed to load images:', error);
        hasError = true;
    }}
    
    return !hasError;
}}

// Function to format scene title from "scene.kitchen" to "Kitchen"
function formatSceneTitle(title) {{
    if (!title) return '';
    
    // If title starts with "scene.", extract the room type
    if (title.startsWith('scene.')) {{
        const roomType = title.substring(6); // Remove "scene." prefix
        
        // Common room type translations
        const translations = {{
            'kitchen': 'Kitchen',
            'corridor': 'Hallway',
            'livingroom': 'Living Room',
            'bedroom': 'Bedroom',
            'bathroom': 'Bathroom',
            'diningroom': 'Dining Room',
            'garage': 'Garage',
            'garden': 'Garden',
            'balcony': 'Balcony',
            'terrace': 'Terrace',
            'entrance': 'Entrance',
            'hall': 'Hall',
            'office': 'Office',
            'studio': 'Studio',
            'laundry': 'Laundry',
            'storage': 'Storage',
            'attic': 'Attic',
            'basement': 'Basement',
            'lobby': 'Lobby',
            'staircase': 'Staircase'
        }};
        
        // Return translation or capitalize the room type
        return translations[roomType] || roomType.charAt(0).toUpperCase() + roomType.slice(1);
    }}
    
    return title;
}}

// Function to get thumbnail for a scene
function getSceneThumbnail(sceneId, scene) {{
    if (scene.type === 'cubemap' && scene.cubeMap && scene.cubeMap.length >= 5) {{
        // Use front face (index 4) for skybox
        return scene.cubeMap[4];
    }} else if (scene.type === 'equirectangular' && scene.panorama) {{
        // Use equirectangular image
        return scene.panorama;
    }}
    return null;
}}

// Function to populate scene navigation
function populateSceneNav() {{
    const navScroll = document.getElementById('scene-nav-scroll');
    const scenes = config.scenes || {{}};
    const defaultScene = config.default?.firstScene;
    
    for (const sceneId in scenes) {{
        const scene = scenes[sceneId];
        const thumbnail = getSceneThumbnail(sceneId, scene);
        
        if (!thumbnail) continue;
        
        // Create navigation item
        const navItem = document.createElement('div');
        navItem.className = 'scene-nav-item';
        navItem.dataset.sceneId = sceneId;
        
        // Add active class to default scene
        if (sceneId === defaultScene) {{
            navItem.classList.add('active');
        }}
        
        // Create thumbnail image
        const img = document.createElement('img');
        img.className = 'scene-nav-thumb';
        img.src = thumbnail;
        const formattedTitle = formatSceneTitle(scene.title || sceneId);
        img.alt = formattedTitle;
        
        // Create title
        const title = document.createElement('div');
        title.className = 'scene-nav-title';
        title.textContent = formattedTitle;
        
        // Assemble item
        navItem.appendChild(img);
        navItem.appendChild(title);
        
        // Add click handler
        navItem.addEventListener('click', function() {{
            // Update active state
            document.querySelectorAll('.scene-nav-item').forEach(item => {{
                item.classList.remove('active');
            }});
            navItem.classList.add('active');
            
            // Load scene
            if (viewer) {{
                viewer.loadScene(sceneId);
            }}
        }});
        
        navScroll.appendChild(navItem);
    }}
}}

// Initialize viewer after loading images
document.addEventListener('DOMContentLoaded', async function() {{
    const success = await loadAllImages();
    
    if (success) {{
        document.getElementById('loading').style.display = 'none';
        document.getElementById('panorama').style.display = 'block';
        document.getElementById('scene-nav').classList.add('loaded');
        
        viewer = pannellum.viewer('panorama', config);
        
        // Populate scene navigation
        populateSceneNav();
        
        // Update active scene when scene changes
        viewer.on('scenechange', function(sceneId) {{
            document.querySelectorAll('.scene-nav-item').forEach(item => {{
                if (item.dataset.sceneId === sceneId) {{
                    item.classList.add('active');
                }} else {{
                    item.classList.remove('active');
                }}
            }});
        }});
    }} else {{
        document.getElementById('loading').style.display = 'none';
        document.getElementById('error').style.display = 'block';
    }}
}});
    </script>
</body>
</html>"""

        return html

    def save_external_assets(self, output_path: str) -> Tuple[str, dict]:
        """Save images as external files and return assets directory path and file paths.

        Returns:
            Tuple of (assets_dir, file_paths) where file_paths is a dict mapping scene_id -> paths
        """
        self.log("Saving external assets...", "→")

        # Create assets directory based on output filename
        output_name = Path(output_path).stem
        assets_dir = f"{output_name}_files"
        assets_path = Path(output_path).parent / assets_dir

        # Create directory structure
        assets_path.mkdir(exist_ok=True)

        file_paths = {}
        total_size = 0

        for scene_id, formats in self.images.items():
            file_paths[scene_id] = {}

            if "equi" in formats:
                # Save equirectangular image
                equi_filename = f"{scene_id}.jpg"
                equi_path = assets_path / equi_filename
                equi_path.write_bytes(formats["equi"])
                file_paths[scene_id]["equi"] = f"{assets_dir}/{equi_filename}"
                total_size += len(formats["equi"])

            if "skybox" in formats:
                # Create skybox directory for this scene
                skybox_dir = assets_path / scene_id
                skybox_dir.mkdir(exist_ok=True)

                file_paths[scene_id]["skybox"] = {}
                for face, image_data in formats["skybox"].items():
                    face_filename = f"{face}.jpg"
                    face_path = skybox_dir / face_filename
                    face_path.write_bytes(image_data)
                    file_paths[scene_id]["skybox"][face] = (
                        f"{assets_dir}/{scene_id}/{face_filename}"
                    )
                    total_size += len(image_data)

        self.log(
            f"Saved {len(file_paths)} scenes to {assets_dir}/ ({total_size / 1024 / 1024:.1f} MB)"
        )
        return assets_dir, file_paths

    def save_to_file(self, html: str, output_path: str):
        """Save HTML to file."""
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)

        file_size = os.path.getsize(output_path)
        self.log(f"Generated {output_path} ({file_size / 1024 / 1024:.1f} MB)")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Download Floorfy virtual tour and create offline HTML viewer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s https://floorfy.com/tour/12345678
  %(prog)s https://floorfy.com/tour/12345678 -o my_tour.html
  %(prog)s https://floorfy.com/tour/12345678 --format skybox
  %(prog)s https://floorfy.com/tour/12345678 --no-music --no-branding
        """,
    )

    parser.add_argument(
        "url", help="Floorfy tour URL (e.g., https://floorfy.com/tour/12345678)"
    )
    parser.add_argument(
        "-o",
        "--output",
        default="tour.html",
        help="Output HTML filename (default: tour.html)",
    )
    parser.add_argument(
        "--format",
        choices=["equi", "skybox", "both"],
        default="equi",
        help="Image format: equi (equirectangular), skybox (6 cube faces), or both (default: equi)",
    )
    parser.add_argument(
        "--no-music", action="store_true", help="Exclude background music"
    )
    parser.add_argument(
        "--no-branding", action="store_true", help="Exclude branding/logos"
    )
    parser.add_argument(
        "--title",
        default="Virtual Tour",
        help="Custom tour title (default: Virtual Tour)",
    )
    parser.add_argument(
        "--external-assets",
        action="store_true",
        help="Save assets as external files instead of embedding (creates a directory)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Verbose output with detailed progress",
    )

    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("Floorfy Virtual Tour Offline Downloader v1.2")
    print("=" * 60 + "\n")

    try:
        # Download assets
        downloader = FloorFyDownloader(
            url=args.url,
            format_type=args.format,
            include_music=not args.no_music,
            include_branding=not args.no_branding,
            verbose=args.verbose,
        )

        config, images, music, branding = downloader.download_all()

        # Build HTML (different paths for embedded vs external assets)
        builder = OfflineHTMLBuilder(config, images, music, branding, args.verbose)
        converter = PannellumConverter(config, args.format, args.verbose)

        if args.external_assets:
            # External assets mode: save images as separate files
            assets_dir, file_paths = builder.save_external_assets(args.output)
            pannellum_config = converter.convert_config_external(file_paths)
            html = builder.build_html_external(pannellum_config, args.title)
            builder.save_to_file(html, args.output)

            print("\n" + "=" * 60)
            print(f"✓ Success! Offline tour saved to: {args.output}")
            print(f"  Assets directory: {assets_dir}/")
            print("")
            print("  To view the tour, start a local web server:")
            print("    python3 -m http.server 8000")
            print(f"  Then open: http://localhost:8000/{args.output}")
            print("")
            print("  (Or use Chrome with --allow-file-access-from-files flag)")
            print("=" * 60 + "\n")
        else:
            # Embedded mode: encode images as Base64 in HTML
            images_base64 = builder.encode_all_images()
            pannellum_config = converter.convert_config(images_base64)
            html = builder.build_html(pannellum_config, args.title)
            builder.save_to_file(html, args.output)

            print("\n" + "=" * 60)
            print(f"✓ Success! Offline tour saved to: {args.output}")
            print("  Open this file in any web browser to view the tour.")
            print("=" * 60 + "\n")

    except KeyboardInterrupt:
        print("\n\n✗ Download cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Error: {e}")
        if args.verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
