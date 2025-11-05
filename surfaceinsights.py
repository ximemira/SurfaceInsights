import streamlit as st
import re
import json
import sqlite3
from datetime import datetime
from typing import List, Dict, Optional
import pandas as pd

# Page config
st.set_page_config(
    page_title="SurfaceInsights",
    page_icon="📐",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Custom CSS for clean, spatial design
st.markdown("""
<style>
    .main {
        padding: 2rem;
    }
    .stTextArea textarea {
        font-family: 'Monaco', 'Courier New', monospace;
        font-size: 0.9rem;
    }
    .metric-card {
        background: #f8f9fa;
        border-left: 4px solid #4a90e2;
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 4px;
    }
    .metric-value {
        font-size: 2rem;
        font-weight: 600;
        color: #2c3e50;
    }
    .metric-label {
        font-size: 0.875rem;
        color: #7f8c8d;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .room-row {
        padding: 0.5rem;
        border-bottom: 1px solid #ecf0f1;
    }
    .room-row:hover {
        background: #f8f9fa;
    }
    div[data-testid="stDataFrame"] {
        border: 1px solid #e0e0e0;
        border-radius: 4px;
    }
</style>
""", unsafe_allow_html=True)


class DatabaseManager:
    """Manage SQLite database for persistent storage"""
    
    def __init__(self, db_path="surfaceinsights.db"):
        self.db_path = db_path
        self.init_db()
    
    def init_db(self):
        """Initialize database schema"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                data TEXT NOT NULL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS rooms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER,
                room_name TEXT NOT NULL,
                dimensions TEXT,
                area_sqft REAL,
                floor_level TEXT,
                raw_text TEXT,
                FOREIGN KEY (session_id) REFERENCES sessions (id) ON DELETE CASCADE
            )
        """)
        conn.commit()
        conn.close()
    
    def create_session(self, name: str, data: dict) -> int:
        """Create a new parsing session"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO sessions (name, created_at, data) VALUES (?, ?, ?)",
            (name, datetime.now().isoformat(), json.dumps(data))
        )
        session_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return session_id
    
    def add_rooms(self, session_id: int, rooms: List[Dict]):
        """Add rooms to a session"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        for room in rooms:
            cursor.execute(
                "INSERT INTO rooms (session_id, room_name, dimensions, area_sqft, floor_level, raw_text) VALUES (?, ?, ?, ?, ?, ?)",
                (session_id, room['name'], room.get('dimensions', ''), room.get('area', 0), room.get('floor', ''), room.get('raw', ''))
            )
        conn.commit()
        conn.close()
    
    def get_sessions(self) -> List[Dict]:
        """Get all sessions"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, created_at FROM sessions ORDER BY created_at DESC")
        sessions = [{"id": row[0], "name": row[1], "created_at": row[2]} for row in cursor.fetchall()]
        conn.close()
        return sessions
    
    def get_session_rooms(self, session_id: int) -> List[Dict]:
        """Get all rooms for a session"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT room_name, dimensions, area_sqft, floor_level FROM rooms WHERE session_id = ?",
            (session_id,)
        )
        rooms = [
            {"name": row[0], "dimensions": row[1], "area": row[2], "floor": row[3]}
            for row in cursor.fetchall()
        ]
        conn.close()
        return rooms
    
    def delete_room(self, session_id: int, room_name: str):
        """Delete a specific room"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM rooms WHERE session_id = ? AND room_name = ?",
            (session_id, room_name)
        )
        conn.commit()
        conn.close()
    
    def delete_session(self, session_id: int):
        """Delete a session and all its rooms"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        cursor.execute("DELETE FROM rooms WHERE session_id = ?", (session_id,))
        conn.commit()
        conn.close()


class RealEstateParser:
    """Parse real estate listing text and extract room dimensions"""
    
    # Common room names in French and English
    ROOM_PATTERNS = {
        'fr': [
            'salon', 'cuisine', 'salle à manger', 'chambre', 'salle de bain',
            'salle d\'eau', 'bureau', 'garage', 'sous-sol', 'balcon',
            'terrasse', 'entrée', 'vestibule', 'garde-robe', 'placard',
            'lingerie', 'salle familiale', 'boudoir'
        ],
        'en': [
            'living room', 'kitchen', 'dining room', 'bedroom', 'bathroom',
            'powder room', 'office', 'garage', 'basement', 'balcony',
            'terrace', 'entrance', 'foyer', 'closet', 'laundry',
            'family room', 'den', 'master bedroom', 'ensuite', 'storage',
            'laundry room', 'office nook'
        ]
    }
    
    # Floor level patterns
    FLOOR_PATTERNS = {
        'rdc': r'(?:rdc|rez-de-chaussée|ground floor|main floor|gf)',
        'basement': r'(?:sous-sol|basement|ba\d*)',
        '2e': r'(?:2e?\s*niveau|2nd\s*floor|second\s*floor|étage|^2$)',
        '3e': r'(?:3e?\s*niveau|3rd\s*floor|third\s*floor|^3$)',
    }
    
    def __init__(self):
        self.dimension_pattern = re.compile(
            r"(\d+(?:[.,]\d+)?)\s*[xX×]\s*(\d+(?:[.,]\d+)?)\s*(?:pi|ft|'|pieds|feet|m)?",
            re.IGNORECASE
        )
        self.area_pattern = re.compile(
            r"(\d+(?:[.,]\d+)?)\s*(?:pc|pi²|ft²|sq\.?\s*ft)",
            re.IGNORECASE
        )
    
    def parse_dimensions(self, text: str) -> Optional[tuple]:
        """Extract dimensions from text"""
        match = self.dimension_pattern.search(text)
        if match:
            width = float(match.group(1).replace(',', '.'))
            length = float(match.group(2).replace(',', '.'))
            return (width, length)
        return None
    
    def parse_area(self, text: str) -> Optional[float]:
        """Extract area from text"""
        match = self.area_pattern.search(text)
        if match:
            return float(match.group(1).replace(',', '.'))
        return None
    
    def detect_floor(self, text: str) -> str:
        """Detect floor level from text"""
        text_lower = text.lower().strip()
        
        # Check for exact numeric matches at the start (for tabular format)
        if re.match(r'^2\s', text) or re.match(r'^2$', text):
            return '2e'
        if re.match(r'^3\s', text) or re.match(r'^3$', text):
            return '3e'
        if re.match(r'^4\s', text) or re.match(r'^4$', text):
            return '4e'
        
        # Check floor patterns
        for floor, pattern in self.FLOOR_PATTERNS.items():
            if re.search(pattern, text_lower, re.IGNORECASE):
                return floor
        
        return 'unknown'
    
    def detect_room_name(self, line: str) -> Optional[str]:
        """Detect room name from a line of text"""
        line_lower = line.lower()
        
        # Check French patterns
        for room in self.ROOM_PATTERNS['fr']:
            if room in line_lower:
                return room.title()
        
        # Check English patterns
        for room in self.ROOM_PATTERNS['en']:
            if room in line_lower:
                return room.title()
        
        return None
    
    def parse_listing(self, text: str) -> List[Dict]:
        """Parse entire listing text and extract all rooms"""
        # Check if it's tabular format
        if self.is_tabular_format(text):
            return self.parse_tabular_listing(text)
        
        # Check if it's single-column format (each cell on separate line)
        if self.is_single_column_format(text):
            return self.parse_single_column_listing(text)
        
        # Otherwise use line-by-line parsing
        rooms = []
        lines = text.split('\n')
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Detect room name
            room_name = self.detect_room_name(line)
            if not room_name:
                continue
            
            # Extract dimensions
            dimensions = self.parse_dimensions(line)
            
            # Extract or calculate area
            area = self.parse_area(line)
            if not area and dimensions:
                area = dimensions[0] * dimensions[1]
            
            # Detect floor
            floor = self.detect_floor(line)
            
            room_data = {
                'name': room_name,
                'dimensions': f"{dimensions[0]} x {dimensions[1]}" if dimensions else '',
                'area': area if area else 0,
                'floor': floor,
                'raw': line
            }
            
            rooms.append(room_data)
        
        return rooms
    
    def is_single_column_format(self, text: str) -> bool:
        """Detect if text is single-column format (each table cell on separate line)"""
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        
        if len(lines) < 8:  # Need at least 2 rooms worth of data
            return False
        
        # Look for specific headers in first 10 lines
        has_room_header = any(line.lower().strip() == 'room' for line in lines[:10])
        has_dimens_header = any('dimens' in line.lower() for line in lines[:10])
        has_level_header = any(line.lower().strip() == 'level' for line in lines[:10])
        
        if has_room_header and has_dimens_header:
            return True
        
        # Check for pattern without headers: floor level, room name, dimensions, metric
        # Pattern: short text (GF, 2, BA1), room name, dimension with X or x, metric dimension
        pattern_matches = 0
        i = 0
        while i < min(len(lines) - 3, 20):  # Check first 5 potential rows
            line1 = lines[i].strip()
            line2 = lines[i + 1].strip() if i + 1 < len(lines) else ''
            line3 = lines[i + 2].strip() if i + 2 < len(lines) else ''
            line4 = lines[i + 3].strip() if i + 3 < len(lines) else ''
            
            # Check if matches pattern: floor (short), room name, imperial dim, metric dim
            is_floor = len(line1) < 5 and (line1.upper() in ['GF', '2', '3', '4', 'BA', 'BA1', 'BA2'] or line1.isdigit())
            has_room = len(line2) > 2 and len(line2) < 30
            has_imperial = 'x' in line3.lower() and 'ft' in line3.lower()
            has_metric = 'x' in line4.lower() and 'm' in line4.lower()
            
            if is_floor and has_room and has_imperial:
                pattern_matches += 1
            
            i += 4
        
        return pattern_matches >= 2
    
    def parse_single_column_listing(self, text: str) -> List[Dict]:
        """Parse single-column format where each cell is on a separate line"""
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        rooms = []
        
        # Find where data starts by looking for first line that's NOT a header
        # Headers are exact matches or very short lines with these keywords
        def is_header_line(line):
            line_lower = line.lower().strip()
            # Exact header matches
            if line_lower in ['level', 'room', 'imperial', 'dimens.', 'metric', 'floor covering']:
                return True
            # Short lines (< 20 chars) containing header keywords
            if len(line) < 20 and any(kw in line_lower for kw in ['imperial', 'metric', 'dimens']):
                return True
            return False
        
        data_start = 0
        for i, line in enumerate(lines):
            if not is_header_line(line):
                data_start = i
                break
        
        if data_start == 0:
            return []
        
        # Pattern is: Level, Room, Imperial Dims, Metric Dims (4 lines per room)
        lines_per_row = 4
        
        # Parse rows
        i = data_start
        while i + 2 < len(lines):
            level_val = lines[i]
            room_val = lines[i + 1] if i + 1 < len(lines) else ''
            imperial_val = lines[i + 2] if i + 2 < len(lines) else ''
            
            # Stop if we encounter a header
            if is_header_line(room_val) or is_header_line(imperial_val):
                break
            
            # Skip invalid rooms
            if not room_val or len(room_val) < 2:
                i += 1
                continue
            
            # Extract dimensions from imperial value
            dimensions = self.parse_dimensions(imperial_val)
            
            # If no dimensions found, might be misaligned - skip
            if not dimensions:
                i += 1
                continue
            
            # Calculate area
            area = dimensions[0] * dimensions[1]
            
            # Detect floor from level value
            floor = self.detect_floor(level_val)
            
            room_data = {
                'name': room_val.title(),
                'dimensions': f"{dimensions[0]} x {dimensions[1]}",
                'area': area,
                'floor': floor,
                'raw': f"{level_val} | {room_val} | {imperial_val}"
            }
            
            rooms.append(room_data)
            i += lines_per_row
        
        return rooms
    
    def is_tabular_format(self, text: str) -> bool:
        """Detect if text is in tabular format (has columns with tabs or multiple spaces)"""
        lines = text.split('\n')
        # Check if we have multiple lines with consistent column separators
        tab_count = sum(1 for line in lines if '\t' in line)
        multi_space_count = sum(1 for line in lines if '  ' in line)  # 2+ spaces
        
        return (tab_count > 2) or (multi_space_count > 3)
    
    def parse_tabular_listing(self, text: str) -> List[Dict]:
        """Parse tabular format listings (e.g., Level | Room | Dimensions)"""
        rooms = []
        lines = text.split('\n')
        
        # Try to identify header row and column indices
        header_row = None
        level_col = None
        room_col = None
        imperial_col = None
        metric_col = None
        
        for i, line in enumerate(lines):
            line_lower = line.lower()
            if 'room' in line_lower and ('dimens' in line_lower or 'level' in line_lower):
                header_row = i
                # Try to identify columns
                parts = re.split(r'\t+|\s{2,}', line)
                for j, part in enumerate(parts):
                    part_lower = part.lower().strip()
                    if 'level' in part_lower:
                        level_col = j
                    elif 'room' in part_lower:
                        room_col = j
                    elif 'imperial' in part_lower:
                        imperial_col = j
                    elif 'metric' in part_lower:
                        metric_col = j
                break
        
        # Parse data rows
        start_row = (header_row + 1) if header_row is not None else 0
        
        for line in lines[start_row:]:
            line = line.strip()
            if not line:
                continue
            
            # Split by tabs or multiple spaces
            parts = re.split(r'\t+|\s{2,}', line)
            
            # Skip if not enough columns
            if len(parts) < 2:
                continue
            
            # Extract data based on identified columns or position
            floor_text = ''
            room_name = ''
            dimensions_text = ''
            
            if level_col is not None and level_col < len(parts):
                floor_text = parts[level_col].strip()
            elif len(parts) > 0:
                floor_text = parts[0].strip()
            
            if room_col is not None and room_col < len(parts):
                room_name = parts[room_col].strip()
            elif len(parts) > 1:
                room_name = parts[1].strip()
            
            # Prefer imperial dimensions
            if imperial_col is not None and imperial_col < len(parts):
                dimensions_text = parts[imperial_col].strip()
            elif metric_col is not None and metric_col < len(parts):
                dimensions_text = parts[metric_col].strip()
            elif len(parts) > 2:
                dimensions_text = parts[2].strip()
            
            # Skip header-like rows
            if 'level' in room_name.lower() or 'room' in dimensions_text.lower():
                continue
            
            # Skip if no valid room name
            if not room_name or len(room_name) < 2:
                continue
            
            # Extract dimensions
            dimensions = self.parse_dimensions(dimensions_text)
            
            # Calculate area
            area = 0
            if dimensions:
                area = dimensions[0] * dimensions[1]
            else:
                # Try to extract area directly
                area = self.parse_area(dimensions_text)
                if area:
                    area = area
            
            # Detect floor from floor_text
            floor = self.detect_floor(floor_text + ' ' + line)
            
            room_data = {
                'name': room_name.title(),
                'dimensions': f"{dimensions[0]} x {dimensions[1]}" if dimensions else '',
                'area': area if area else 0,
                'floor': floor,
                'raw': line
            }
            
            rooms.append(room_data)
        
        return rooms


def calculate_summary(rooms: List[Dict]) -> Dict:
    """Calculate summary statistics"""
    total_area = sum(room['area'] for room in rooms)
    
    # Exclude garage, balcony, terrace
    excluded_keywords = ['garage', 'balcon', 'balcony', 'terrasse', 'terrace']
    livable_rooms = [
        room for room in rooms
        if not any(keyword in room['name'].lower() for keyword in excluded_keywords)
    ]
    livable_area = sum(room['area'] for room in livable_rooms)
    
    # Group by floor
    floor_totals = {}
    for room in rooms:
        floor = room['floor']
        floor_totals[floor] = floor_totals.get(floor, 0) + room['area']
    
    # Kitchen area
    kitchen_rooms = [room for room in rooms if 'cuisine' in room['name'].lower() or 'kitchen' in room['name'].lower()]
    kitchen_area = sum(room['area'] for room in kitchen_rooms)
    
    return {
        'total_area': total_area,
        'livable_area': livable_area,
        'kitchen_area': kitchen_area,
        'floor_totals': floor_totals,
        'room_count': len(rooms)
    }


def main():
    # Initialize database
    db = DatabaseManager()
    
    # Initialize parser
    parser = RealEstateParser()
    
    # Header
    st.title("📐 SurfaceInsights")
    st.caption("Parse real estate listings and compute surface areas")
    
    # Layout: two columns
    col1, col2 = st.columns([1, 1])
    
    with col1:
        st.subheader("Input")
        
        # Text input area
        input_text = st.text_area(
            "Paste listing text",
            height=400,
            placeholder="Paste your Centris/MLS listing text here...\n\nExample:\nSalon 15 x 20 pi\nCuisine 12 x 14 pi\nChambre principale 14 x 16 pi"
        )
        
        col_btn1, col_btn2, col_btn3 = st.columns([1, 1, 1])
        
        with col_btn1:
            parse_btn = st.button("Parse", type="primary", use_container_width=True)
        
        with col_btn2:
            save_btn = st.button("Save Session", use_container_width=True)
        
        with col_btn3:
            clear_btn = st.button("Clear", use_container_width=True)
        
        # Parse action
        if parse_btn and input_text:
            rooms = parser.parse_listing(input_text)
            if rooms:
                st.session_state['current_rooms'] = rooms
                st.success(f"Parsed {len(rooms)} rooms")
            else:
                st.warning("No rooms detected. Try pasting listing text with dimensions.")
        
        # Clear action
        if clear_btn:
            st.session_state['current_rooms'] = []
            st.rerun()
        
        # Save session
        if save_btn and 'current_rooms' in st.session_state and st.session_state['current_rooms']:
            session_name = f"Session {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            session_id = db.create_session(session_name, {})
            db.add_rooms(session_id, st.session_state['current_rooms'])
            st.success(f"Saved as '{session_name}'")
    
    with col2:
        st.subheader("Summary")
        
        # Display current rooms
        if 'current_rooms' in st.session_state and st.session_state['current_rooms']:
            rooms = st.session_state['current_rooms']
            summary = calculate_summary(rooms)
            
            # Summary metrics
            metric_col1, metric_col2, metric_col3 = st.columns(3)
            
            with metric_col1:
                st.metric("Total Area", f"{summary['total_area']:.0f} sq ft")
            
            with metric_col2:
                st.metric("Livable Area", f"{summary['livable_area']:.0f} sq ft")
            
            with metric_col3:
                st.metric("Kitchen", f"{summary['kitchen_area']:.0f} sq ft")
            
            # Floor breakdown
            if summary['floor_totals']:
                st.markdown("**By Floor:**")
                floor_cols = st.columns(len(summary['floor_totals']))
                for idx, (floor, area) in enumerate(summary['floor_totals'].items()):
                    with floor_cols[idx]:
                        st.metric(floor.upper(), f"{area:.0f} sq ft")
            
            st.markdown("---")
            
            # Room table
            st.markdown("**Room Details:**")
            df = pd.DataFrame(rooms)
            df = df[['name', 'dimensions', 'area', 'floor']]
            df.columns = ['Room', 'Dimensions', 'Area (sq ft)', 'Floor']
            df['Area (sq ft)'] = df['Area (sq ft)'].apply(lambda x: f"{x:.1f}" if x > 0 else "-")
            
            # Display with delete buttons
            for idx, room in enumerate(rooms):
                col_room, col_dims, col_area, col_floor, col_delete = st.columns([3, 2, 2, 1.5, 1])
                
                with col_room:
                    st.text(room['name'])
                with col_dims:
                    st.text(room['dimensions'] if room['dimensions'] else '-')
                with col_area:
                    st.text(f"{room['area']:.1f}" if room['area'] > 0 else '-')
                with col_floor:
                    st.text(room['floor'])
                with col_delete:
                    if st.button("🗑️", key=f"del_{idx}"):
                        st.session_state['current_rooms'].pop(idx)
                        st.rerun()
        else:
            st.info("Paste listing text and click Parse to see results")
    
    # Saved sessions section
    st.markdown("---")
    st.subheader("Saved Sessions")
    
    sessions = db.get_sessions()
    
    if sessions:
        for session in sessions:
            col_name, col_date, col_view, col_del = st.columns([3, 2, 1, 1])
            
            with col_name:
                st.text(session['name'])
            with col_date:
                st.text(session['created_at'][:16])
            with col_view:
                if st.button("View", key=f"view_{session['id']}"):
                    rooms = db.get_session_rooms(session['id'])
                    st.session_state['current_rooms'] = rooms
                    st.rerun()
            with col_del:
                if st.button("Delete", key=f"delete_{session['id']}"):
                    db.delete_session(session['id'])
                    st.rerun()
    else:
        st.info("No saved sessions yet")


if __name__ == "__main__":
    # Initialize session state
    if 'current_rooms' not in st.session_state:
        st.session_state['current_rooms'] = []
    
    main()
