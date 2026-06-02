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

def label_pdf(pdf_path, inplace=False):
    """
    Reads the PDF, detects sheet numbers, and writes page labels to the output file.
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
                    if SHEET_PATTERN.match(line):
                        candidates.append((y, line))
        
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
        else:
            writer.set_page_label(idx, idx, prefix=f"Page {idx + 1}")
            print(f"  Page {idx + 1:03d} -> WARNING: Detection failed, using fallback label 'Page {idx + 1}'")
            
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
    parser.add_argument("pdf_path", nargs="?", default="US Master Construction Set_05-28-2026.pdf",
                        help="Path to the PDF file")
    parser.add_argument("--inplace", action="store_true",
                        help="Save the labeled PDF over the original file and keep a .bak backup.")
    
    args = parser.parse_args()
    label_pdf(args.pdf_path, inplace=args.inplace)
