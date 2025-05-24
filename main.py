import xml.etree.ElementTree as ET
import os # Added for os.path.basename

def format_timecode(frames, fps=30):
    """Convert frame number to timecode format HH:MM:SS:FF"""
    if frames is None or frames == "Unknown":
        return "00:00:00:00"
    
    try: # Added error handling for frame conversion
        frames = int(frames)
    except ValueError:
        return "00:00:00:00" # Return default if conversion fails

    hours = frames // (3600 * fps)
    frames %= 3600 * fps
    minutes = frames // (60 * fps)
    frames %= 60 * fps
    seconds = frames // fps
    frames %= fps
    
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}:{frames:02d}"

def parse_xml_for_clips(xml_file):
    # Parse the XML file
    tree = ET.parse(xml_file)
    root = tree.getroot()
    
    # Find all clipitem elements
    results = []
    
    # Get sequence name for title
    sequence_name = "Sequence 1"  # Default value
    sequence_elem = root.find(".//sequence")
    if sequence_elem is not None and sequence_elem.find("name") is not None:
        sequence_name = sequence_elem.find("name").text
    
    # Look for clipitems in video tracks to align with EDL generation logic
    # Using video tracks helps in ordering and context for EDL
    video_tracks = root.findall('.//video/track')
    
    for track in video_tracks:
        clipitems = track.findall('./clipitem')
        for clip_elem in clipitems: # Renamed clip to clip_elem to avoid conflict
            # Extract the clip name
            name = clip_elem.find('name').text if clip_elem.find('name') is not None else "Unknown"
            
            # Extract the file ID and additional details
            file_elem = clip_elem.find('file')
            if file_elem is not None:
                file_id = file_elem.get('id', "Unknown ID")
                
                # Extract timecode information
                timecode_elem = file_elem.find('.//timecode/string')
                source_tc_original = timecode_elem.text if timecode_elem is not None else "00:00:00:00"
                
                # Extract in and out points
                in_point_frames = clip_elem.find('in').text if clip_elem.find('in') is not None else "0"
                out_point_frames = clip_elem.find('out').text if clip_elem.find('out') is not None else "0"
                start_point_frames = clip_elem.find('start').text if clip_elem.find('start') is not None else "0"
                end_point_frames = clip_elem.find('end').text if clip_elem.find('end') is not None else "0"

                # Extract filename from pathurl if available (for EDL)
                pathurl_elem = file_elem.find('pathurl')
                filename_for_edl = f"{name}.mov" # Default
                if pathurl_elem is not None and pathurl_elem.text:
                    path = pathurl_elem.text
                    filename_for_edl = os.path.basename(path)

                # Calculate base frames from source_tc_original for EDL calculations
                tc_parts = source_tc_original.split(':')
                base_frames = 0
                if len(tc_parts) == 4:
                    try:
                        base_frames = (
                            int(tc_parts[0]) * 3600 * 30 +  # Hours
                            int(tc_parts[1]) * 60 * 30 +    # Minutes
                            int(tc_parts[2]) * 30 +         # Seconds
                            int(tc_parts[3])                # Frames
                        )
                    except ValueError:
                        base_frames = 0 # Default if parts are not integers

                # Add to results
                clip_info = {
                    'name': name,
                    'file_id': file_id,
                    'timecode': source_tc_original, # Original timecode string for CSV/TXT
                    'in_frames': in_point_frames,
                    'out_frames': out_point_frames,
                    'start_frames': start_point_frames,
                    'end_frames': end_point_frames,
                    'filename_for_edl': filename_for_edl,
                    'base_frames_for_edl': base_frames
                }
                
                # Check if this exact combination is already in results (optional, EDL might need all instances)
                # For now, let's keep all instances as EDL events are sequential
                results.append(clip_info)
    
    return results, sequence_name

def display_results(clips):
    print(f"Found {len(clips)} unique clips:")
    print("=" * 80)
    
    for i, clip in enumerate(clips, 1):
        print(f"Clip {i}:")
        print(f"  Name/ID: {clip['name']} ({clip['file_id']})")
        print(f"  Timecode: {clip['timecode']}")
        # Using frame numbers directly as per original main.py for display
        print(f"  Points: IN:{clip['in_frames']} OUT:{clip['out_frames']} START:{clip['start_frames']} END:{clip['end_frames']}")
        print("-" * 80)

# New function to export to EDL
def export_to_edl(clips, sequence_name, output_edl_file):
    edl_content = [
        f"TITLE: {sequence_name}",
        "FCM: NON-DROP FRAME",
        ""  # Empty line after header
    ]
    
    event_number = 1
    for clip in clips:
        # Calculate source in/out and record in/out timecodes for EDL
        source_in_tc = format_timecode(int(clip['in_frames']) + clip['base_frames_for_edl'] if clip['in_frames'] != "Unknown" else None)
        source_out_tc = format_timecode(int(clip['out_frames']) + clip['base_frames_for_edl'] if clip['out_frames'] != "Unknown" else None)
        record_in_tc = format_timecode(clip['start_frames'])
        record_out_tc = format_timecode(clip['end_frames'])
        
        edl_entry = [
            f"{event_number:03d}    {clip['file_id']} V C        {source_in_tc} {source_out_tc} {record_in_tc} {record_out_tc}",
            f"* FROM CLIP NAME: {clip['filename_for_edl']}",
            ""  # Empty line between entries
        ]
        
        edl_content.extend(edl_entry)
        event_number += 1
    
    with open(output_edl_file, 'w') as f:
        f.write('\\n'.join(edl_content))
    print(f"EDL content generated for {event_number -1} clips.")


def export_to_csv(clips, output_csv_file):
    with open(output_csv_file, 'w') as f:
        f.write("Name,File ID,Timecode,In_Frames,Out_Frames,Start_Frames,End_Frames\\n") # Header updated
        for clip in clips:
            # Using frame numbers as per original main.py for CSV
            f.write(f"{clip['name']},{clip['file_id']},{clip['timecode']},{clip['in_frames']},{clip['out_frames']},{clip['start_frames']},{clip['end_frames']}\\n")

def export_to_txt(clips, output_txt_file):
    with open(output_txt_file, 'w') as f:
        f.write(f"Found {len(clips)} clips (events for EDL, unique entries for original logic might differ):\n") # Clarified count meaning
        f.write("=" * 80 + "\\n")
        for i, clip in enumerate(clips, 1):
            f.write(f"Clip {i}:\\n")
            f.write(f"  Name/ID: {clip['name']} ({clip['file_id']})\\n")
            f.write(f"  Source Timecode: {clip['timecode']}\\n") # Clarified this is source TC
            # Using frame numbers as per original main.py for TXT
            f.write(f"  Points (Frames): IN:{clip['in_frames']} OUT:{clip['out_frames']} START:{clip['start_frames']} END:{clip['end_frames']}\\n")
            f.write(f"  EDL Filename: {clip['filename_for_edl']}\\n")
            f.write("-" * 80 + "\\n")

def main():
    xml_file = "HR_100_v001.xml" # Default, can be changed
    base_filename = os.path.splitext(xml_file)[0] # To create output filenames

    output_csv_file = f'{base_filename}_clip_timecodes.csv'
    output_txt_file = f'{base_filename}_clip_timecodes.txt'
    output_edl_file = f'{base_filename}_converted.edl'
    
    try:
        clips, sequence_name = parse_xml_for_clips(xml_file) # Now returns sequence_name too
        
        if not clips:
            print("No clips found in the XML file.")
            return

        display_results(clips) # Display to console
        
        # Export to CSV
        export_to_csv(clips, output_csv_file)
        
        # Export to TXT
        export_to_txt(clips, output_txt_file)

        # Export to EDL
        export_to_edl(clips, sequence_name, output_edl_file)
        
        print("\nResults exported to:") # Corrected f-string
        print(f"  CSV: {output_csv_file}")
        print(f"  TXT: {output_txt_file}")
        print(f"  EDL: {output_edl_file}")
        
    except Exception as e:
        print(f"Error processing file: {e}")

if __name__ == "__main__":
    main()