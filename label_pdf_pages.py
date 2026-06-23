#!/usr/bin/env python3
"""
PDF Page Labeling Script for Costco/MG2 Construction Drawing Sets (pypdf version)

This script extracts the drawing sheet number (e.g., TS101, A101, A202.1, PH-A101) 
found in the bottom-right corner of each page and applies it as the official 
PDF Page Label metadata in the document.

Requirements:
    pip install pypdf

Usage:
    python label_pdf_pages.py [path_to_pdf] [--inplace]
"""

import os
import sys
import re
import argparse
import pypdf

# Regex pattern to match typical Costco/MG2 sheet numbers
SHEET_PATTERN = re.compile(r'^[A-Z][A-Z0-9-]*\d+(?:\.\d+)?[A-Za-z0-9-]*$')

def extract_sheets_from_text(text):
    """
    Splits text block into words and extracts tokens matching Costco/MG2 sheet numbers.
    """
    words = re.split(r'[\s/:\(\),]+', text)
    sheets = []
    for w in words:
        w_clean = w.strip('.-')
        if SHEET_PATTERN.match(w_clean):
            sheets.append(w_clean)
    return sheets

def label_pdf(pdf_path, inplace=False, local_links=False):
    """
    Reads the PDF, detects sheet numbers, and writes page labels to the output file.
    Optionally converts online Autodesk/Forma links to local page links.
    """
    if not os.path.exists(pdf_path):
        print(f"Error: File not found at '{pdf_path}'")
        sys.exit(1)
        
    print(f"Opening PDF: {pdf_path}")
    reader = pypdf.PdfReader(pdf_path)
    total_pages = len(reader.pages)
    print(f"Total pages: {total_pages}")
    
    writer = pypdf.PdfWriter()
    success_count = 0
    sheet_to_page = {}
    cached_text_blocks = {}
    
    print("\nDetecting sheet numbers for each page...")
    for idx in range(total_pages):
        page = reader.pages[idx]
        width = float(page.mediabox.width)
        height = float(page.mediabox.height)
        
        found_blocks = []
        
        def visitor(text, cm, tm, font_dict, font_size):
            t = text.strip()
            if t:
                x = tm[4]
                y = tm[5]
                found_blocks.append((x, y, t))
        
        # Extract text using visitor
        page.extract_text(visitor_text=visitor)
        
        # Filter candidates in the bottom-right quadrant: X > 80% of width, Y < 18% of height
        candidates = []
        for x, y, text in found_blocks:
            if x > width * 0.80 and y < height * 0.18:
                lines = [line.strip() for line in text.split('\n') if line.strip()]
                for line in lines:
                    sheets = extract_sheets_from_text(line)
                    for s in sheets:
                        candidates.append((y, s))
        
        # Add page to writer
        writer.add_page(page)
        
        sheet_num = None
        if candidates:
            # Sort by Y ascending (lowest first, which is the sheet number in the bottom right corner)
            candidates.sort(key=lambda item: item[0])
            sheet_num = candidates[0][1]
            success_count += 1
            writer.set_page_label(idx, idx, prefix=sheet_num)
            print(f"  Page {idx + 1:03d} -> {sheet_num}")
            sheet_to_page[sheet_num] = idx
        else:
            writer.set_page_label(idx, idx, prefix=f"Page {idx + 1}")
            print(f"  Page {idx + 1:03d} -> WARNING: Detection failed, using fallback label 'Page {idx + 1}'")
            
        if local_links:
            # Pre-filter and cache only text blocks containing sheet numbers
            sheet_blocks = []
            for x, y, text in found_blocks:
                sheets = extract_sheets_from_text(text)
                if sheets:
                    sheet_blocks.append((x, y, sheets))
            cached_text_blocks[idx] = sheet_blocks
            
    # Link conversion pass
    if local_links:
        print("\nConverting online Autodesk/Forma links to local page links...")
        converted_count = 0
        writer_pages = writer.pages
        for idx in range(total_pages):
            page = writer_pages[idx]
            
            # Check if page has any link annotations first to skip scanning if none
            has_links = False
            if "/Annots" in page:
                annots = page["/Annots"]
                if hasattr(annots, "get_object"):
                    annots_obj = annots.get_object()
                else:
                    annots_obj = annots
                for annot in annots_obj:
                    annot_obj = annot.get_object()
                    if annot_obj.get("/Subtype") == "/Link":
                        has_links = True
                        break
            
            if not has_links:
                continue
                
            sheet_blocks = cached_text_blocks.get(idx, [])
            if not sheet_blocks:
                continue
                
            annots = page["/Annots"]
            if hasattr(annots, "get_object"):
                annots_obj = annots.get_object()
            else:
                annots_obj = annots
                
            for annot in annots_obj:
                annot_obj = annot.get_object()
                if annot_obj.get("/Subtype") != "/Link":
                    continue
                    
                action = annot_obj.get("/A")
                if not action:
                    continue
                    
                action_obj = action.get_object()
                if action_obj.get("/S") != "/URI":
                    continue
                    
                uri = action_obj.get("/URI")
                if not uri or "acc.autodesk.com" not in uri:
                    continue
                    
                rect = annot_obj.get("/Rect")
                x1, y1, x2, y2 = float(rect[0]), float(rect[1]), float(rect[2]), float(rect[3])
                
                # Match to the closest sheet number on the page using pre-filtered cache
                best_sheet = None
                min_dist = float('inf')
                for tx, ty, sheets in sheet_blocks:
                    h_dist = 0
                    if tx < x1:
                        h_dist = x1 - tx
                    elif tx > x2:
                        h_dist = tx - x2
                        
                    v_dist = 0
                    if ty < y1:
                        v_dist = y1 - ty
                    elif ty > y2:
                        v_dist = ty - y2
                        
                    if v_dist < 35 and h_dist < 80:
                        dist = (h_dist**2 + v_dist**2)**0.5
                        if dist < min_dist:
                            min_dist = dist
                            best_sheet = sheets[-1]
                            
                if best_sheet and best_sheet in sheet_to_page:
                    target_page_idx = sheet_to_page[best_sheet]
                    target_page = writer_pages[target_page_idx]
                    target_page_ref = target_page.indirect_reference
                    
                    from pypdf.generic import NameObject, ArrayObject
                    
                    # Convert to GoTo action
                    action_obj[NameObject("/S")] = NameObject("/GoTo")
                    if NameObject("/URI") in action_obj:
                        del action_obj[NameObject("/URI")]
                    if NameObject("/IsMap") in action_obj:
                        del action_obj[NameObject("/IsMap")]
                        
                    dest_array = ArrayObject([target_page_ref, NameObject("/Fit")])
                    action_obj[NameObject("/D")] = dest_array
                    
                    converted_count += 1
                    print(f"  Page {idx + 1:03d}: Converted link to local Sheet {best_sheet} (Page {target_page_idx + 1})")
        print(f"Successfully converted {converted_count} links to local pages.")

    # Determine output path
    if inplace:
        backup_path = pdf_path + ".bak"
        print(f"\nSaving in-place. Creating backup at: {backup_path}")
        if os.path.exists(backup_path):
            os.remove(backup_path)
        os.rename(pdf_path, backup_path)
        output_path = pdf_path
    else:
        base, ext = os.path.splitext(pdf_path)
        output_path = f"{base}_labeled{ext}"
        
    print(f"Saving labeled PDF to: {output_path}")
    with open(output_path, "wb") as f:
        writer.write(f)
    
    print(f"\nProcessing Complete!")
    print(f"Successfully labeled: {success_count} / {total_pages} pages ({success_count/total_pages*100:.1f}%)")
    return output_path

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Label PDF pages with sheet numbers found in the bottom-right corner.")
    parser.add_argument("pdf_path", nargs="?", default="Default_SET.pdf",
                        help="Path to the PDF file")
    parser.add_argument("--inplace", action="store_true",
                        help="Save the labeled PDF over the original file and keep a .bak backup.")
    parser.add_argument("--local-links", action="store_true",
                        help="Convert online Autodesk/Forma links to local page links if they refer to sheets in the PDF.")
    
    args = parser.parse_args()
    label_pdf(args.pdf_path, inplace=args.inplace, local_links=args.local_links)
