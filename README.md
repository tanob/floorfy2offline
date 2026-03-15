# Floorfy Virtual Tour Offline Downloader

A Python 3 tool that downloads Floorfy virtual tour assets and creates a self-contained offline HTML viewer using the Pannellum panorama viewer.

## Features

- ✅ **Download complete virtual tours** from Floorfy
- ✅ **Multiple image formats**: Equirectangular or Skybox (cube faces)
- ✅ **Flexible output**: Single HTML file with embedded assets OR separate asset files
- ✅ **Fully offline**: No external dependencies, works without internet
- ✅ **Navigation hotspots**: Preserved from original tour
- ✅ **Optional assets**: Include/exclude music and branding
- ✅ **Progress tracking**: Visual feedback during download

## Requirements

- Python 3.7 or higher
- Internet connection (for downloading)
- Web browser (for viewing the generated HTML)

## Installation

1. Clone or download this repository
2. Install dependencies:

```bash
pip install -r requirements.txt
```

Or using a virtual environment (recommended):

```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

### Basic Usage

Download a tour and create an offline HTML viewer:

```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678
```

This creates `tour.html` in the current directory.

### Specify Output Filename

```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 -o my_home.html
```

### Image Format Options

**Equirectangular (default)** - Smaller file size, faster download:
```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 --format equi
```

**Skybox** - Higher quality, 6 cube face images per scene:
```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 --format skybox
```

**Both formats** - Download both (largest file size):
```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 --format both
```

### Exclude Optional Assets

**Exclude background music:**
```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 --no-music
```

**Exclude branding/logos:**
```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 --no-branding
```

**Minimal tour (no extras):**
```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 --no-music --no-branding
```

### Custom Title

```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 --title "My Dream House"
```

### Verbose Output

Get detailed progress information:

```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 -v
```

### External Assets Mode

By default, the tool creates a single HTML file with all images embedded as Base64. For better performance with large tours or easier asset management, you can save assets as separate files:

```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 --external-assets
```

This creates:
- `tour.html` - Main HTML file (~100 KB)
- `tour_files/` - Directory containing all panorama images

**Benefits of external assets:**
- Smaller HTML file size
- Faster browser loading and parsing
- Easier to manage individual images
- Better for version control

**Equirectangular format structure:**
```
tour.html
tour_files/
  ├── scene_id_1.jpg
  ├── scene_id_2.jpg
  └── scene_id_3.jpg
```

**Skybox format structure:**
```
tour.html
tour_files/
  ├── scene_id_1/
  │   ├── f.jpg (front)
  │   ├── b.jpg (back)
  │   ├── l.jpg (left)
  │   ├── r.jpg (right)
  │   ├── u.jpg (up)
  │   └── d.jpg (down)
  └── scene_id_2/
      └── ...
```

### Complete Example

```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 \
  -o madrid_apartment.html \
  --format equi \
  --title "Madrid Apartment Tour" \
  --no-branding \
  -v
```

## Command-Line Options

```
usage: floorfy2offline.py [-h] [-o OUTPUT] [--format {equi,skybox,both}]
                          [--no-music] [--no-branding] [--title TITLE]
                          [--external-assets] [-v]
                          url

positional arguments:
  url                   Floorfy tour URL (e.g., https://floorfy.com/tour/12345678)

optional arguments:
  -h, --help            show this help message and exit
  -o OUTPUT, --output OUTPUT
                        Output HTML filename (default: tour.html)
  --format {equi,skybox,both}
                        Image format: equi (equirectangular), skybox (6 cube
                        faces), or both (default: equi)
  --no-music            Exclude background music
  --no-branding         Exclude branding/logos
  --title TITLE         Custom tour title (default: Virtual Tour)
  --external-assets     Save assets as external files instead of embedding
                        (creates a directory)
  -v, --verbose         Verbose output with detailed progress
```

## Output Modes

### Embedded Assets Mode (Default)

Creates a single self-contained HTML file with all assets Base64-encoded:

```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 -o tour.html
```

**Output:**
- `tour.html` - Single file (20-80 MB)

**Pros:**
- Single file to share/distribute
- No external dependencies
- Simple file management

**Cons:**
- Large file size
- Slower browser loading
- Difficult to edit individual images

### External Assets Mode

Saves assets as separate files with relative paths:

```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 -o tour.html --external-assets
```

**Output:**
- `tour.html` - Main HTML (~100 KB)
- `tour_files/` - Asset directory (20-80 MB)

**Pros:**
- Smaller HTML file
- Faster browser loading
- Easy to replace/edit images
- Better for version control

**Cons:**
- Multiple files to manage
- Must keep directory structure intact
- Slightly more complex distribution
- Requires local web server for viewing (see below)

### Comparison

| Feature | Embedded Mode | External Assets Mode |
|---------|--------------|---------------------|
| HTML file size | 20-80 MB | ~100 KB |
| Total size | Same | Same |
| Browser load time | Slower | Faster |
| Distribution | ✅ Single file | 📁 HTML + folder |
| Image editing | ❌ Difficult | ✅ Easy |
| Version control | ❌ Large diffs | ✅ Small diffs |

## Output

### Embedded Mode Output

Single HTML file containing:
- All panoramic images (Base64 encoded)
- Pannellum viewer (JS + CSS)
- Navigation hotspots
- Scene configuration
- Optional music and branding

**File sizes** (approximate):
- Equirectangular: 20-80 MB (depends on number of scenes)
- Skybox: 50-200 MB (higher quality, larger files)

### External Assets Mode Output

Separate files:
- HTML file (~100 KB) with embedded Pannellum viewer
- Asset directory with panorama images (original quality)
- Relative paths for portability

## How It Works

1. **Downloads tour data**: Fetches the tour page and configuration JSON
2. **Extracts scenes**: Parses all scene IDs and metadata
3. **Downloads images**: Retrieves equirectangular and/or skybox images
4. **Converts configuration**: Maps Floorfy config to Pannellum format
5. **Generates HTML**: Creates self-contained file with embedded assets

## Technical Details

### Architecture

- **FloorFyDownloader**: Handles downloading all assets from Floorfy
- **PannellumConverter**: Converts Floorfy configuration to Pannellum format
- **OfflineHTMLBuilder**: Generates self-contained HTML with Base64 encoding

### Image Formats

**Equirectangular:**
- Single panoramic image per scene
- 360° × 180° coverage
- Smaller file size
- Faster to load

**Skybox (Cubemap):**
- 6 cube face images per scene (front, back, left, right, up, down)
- Higher quality
- Larger file size
- Better for high-resolution displays

### Pannellum Viewer

The tool uses [Pannellum](https://pannellum.org/), a lightweight WebGL-based panorama viewer:
- Open source (MIT license)
- Cross-browser compatible
- Touch/mouse navigation
- Gyroscope support (mobile)

## Viewing the Tour

### Embedded Mode (Default)

Simply open the HTML file in any browser:

1. Double-click the HTML file, or
2. Drag and drop it into your browser
3. Click and drag to look around
4. Click hotspot icons to navigate between scenes
5. Use mouse wheel or pinch to zoom

### External Assets Mode

Due to browser security (CORS policy), external assets cannot be loaded directly from `file://` protocol. You have two options:

**Option 1: Local Web Server (Recommended)**

```bash
# Navigate to the directory containing the HTML file
cd /path/to/your/tour

# Start a simple web server
python3 -m http.server 8000

# Open in browser: http://localhost:8000/tour.html
```

**Option 2: Browser Flags (Chrome/Edge)**

Launch Chrome/Edge with file access enabled:

```bash
# macOS
open -a "Google Chrome" --args --allow-file-access-from-files

# Linux
google-chrome --allow-file-access-from-files

# Windows
chrome.exe --allow-file-access-from-files
```

Then open the HTML file normally.

**Supported browsers:**
- Chrome/Edge (recommended)
- Firefox
- Safari
- Opera

## Troubleshooting

### "Invalid Floorfy tour URL"
Make sure the URL is in the format: `https://floorfy.com/tour/XXXXXXX`

### "403 Forbidden" errors
Some tours may be private or restricted. The tool can only download publicly accessible tours.

### Large file sizes
Use equirectangular format (`--format equi`) for smaller files, or exclude music/branding (`--no-music --no-branding`).

### "Failed to download Pannellum assets"
Check your internet connection. The tool needs to download Pannellum from CDN.

### Browser won't load the file
Very large HTML files (>200MB) may have trouble loading in some browsers. Try:
- Using `--external-assets` flag for better performance
- Using equirectangular format
- Using Chrome/Edge (better handling of large files)
- Reducing the number of scenes

### External assets mode shows error message
If you see "Unable to Load Local Files" when opening the HTML:
- Use a local web server: `python3 -m http.server 8000`
- Or launch browser with: `chrome --allow-file-access-from-files`
- See "Viewing the Tour" section for details

## Limitations

- Only works with publicly accessible Floorfy tours
- Cannot download private or password-protected tours
- File size can be large (50-200MB with multiple scenes)
- Some older browsers may not support the viewer

## Examples

### Example Output

After running:
```bash
python3 floorfy2offline.py https://floorfy.com/tour/12345678 -o madrid.html
```

You'll see:
```
============================================================
Floorfy Virtual Tour Offline Downloader v1.1
============================================================

✓ Tour ID: 12345678
→ Fetching tour page...
✓ Downloaded tour page (134 KB)
→ Extracting configuration...
✓ Found config: img/properties/35695/12345678/tourimages/config.json
→ Downloading configuration...
✓ Config downloaded (99 KB)
✓ Found 16 scenes
→ Downloading images (equi format)...
  [1/16] equirectangular_12345678_9834636f6ee42
  [2/16] equirectangular_12345678_9834636ea5757
  ...
✓ Downloaded 16 scene images (47.1 MB)
→ Encoding images to Base64...
✓ Encoded 16 scenes
→ Converting configuration...
✓ Mapped 16 scenes
✓ Converted 38 hotspots
→ Building HTML...
→ Downloading Pannellum assets...
✓ Pannellum JS downloaded (55 KB)
✓ Pannellum CSS downloaded (9 KB)
✓ Generated madrid.html (62.8 MB)

============================================================
✓ Success! Offline tour saved to: madrid.html
  Open this file in any web browser to view the tour.
============================================================
```

## Credits

- **Pannellum**: [pannellum.org](https://pannellum.org/) - Panorama viewer
- **Floorfy**: [floorfy.com](https://floorfy.com/) - Virtual tour platform
- Inspired by [floorfy-dl](https://github.com/fdd4s/floorfy-dl) PHP implementation

## License

This tool is provided as-is for personal use. Please respect copyright and terms of service of Floorfy and the tours you download.

## Contributing

Contributions, bug reports, and feature requests are welcome!

## Disclaimer

This tool is not affiliated with or endorsed by Floorfy. Use responsibly and only download tours you have permission to access. Respect copyright and intellectual property rights.
