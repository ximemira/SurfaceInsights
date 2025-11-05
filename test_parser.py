"""
Test script for SurfaceInsights parser
"""

from surfaceinsights import RealEstateParser, calculate_summary

# Test data
test_listings = {
    'french': """
Salon 15 x 20 pi - RDC
Cuisine 12 x 14 pi - RDC
Salle à manger 10 x 12 pi
Chambre principale 14 x 16 pi - 2e niveau
Chambre 2 11 x 13 pi - 2e niveau
Salle de bain 8 x 10 pi - 2e niveau
Garage 20 x 22 pi
Balcon 6 x 10 pi
Sous-sol 400 pc
""",
    'english': """
Living Room 18 x 22 ft - Main Floor
Kitchen 14 x 16 ft - Ground Floor
Dining Room 12 x 14 ft
Master Bedroom 16 x 18 ft - 2nd Floor
Bedroom 2 12 x 14 ft - Second Floor
Bathroom 9 x 11 ft
Garage 22 x 24 ft
Terrace 8 x 12 sq ft
Basement 450 sq ft
""",
    'mixed': """
Salon 15,5 × 18,5 pi - RDC
Kitchen 13 x 15 ft
Chambre 12 x 14 pi - 2e niveau
Bathroom 8 x 9 ft - 2nd floor
Garage 20 x 20 pi
"""
}


def run_tests():
    parser = RealEstateParser()
    
    print("=" * 60)
    print("SurfaceInsights Parser Tests")
    print("=" * 60)
    
    for listing_type, text in test_listings.items():
        print(f"\n{listing_type.upper()} LISTING:")
        print("-" * 60)
        
        rooms = parser.parse_listing(text)
        
        if not rooms:
            print("No rooms detected!")
            continue
        
        # Display parsed rooms
        print(f"\nParsed {len(rooms)} rooms:\n")
        for room in rooms:
            print(f"  {room['name']:<20} | {room['dimensions']:<12} | "
                  f"{room['area']:>6.1f} sq ft | {room['floor']:<10}")
        
        # Calculate summary
        summary = calculate_summary(rooms)
        
        print(f"\nSUMMARY:")
        print(f"  Total Area:       {summary['total_area']:.0f} sq ft")
        print(f"  Livable Area:     {summary['livable_area']:.0f} sq ft")
        print(f"  Kitchen Area:     {summary['kitchen_area']:.0f} sq ft")
        print(f"  Room Count:       {summary['room_count']}")
        
        if summary['floor_totals']:
            print(f"\n  By Floor:")
            for floor, area in summary['floor_totals'].items():
                print(f"    {floor.upper():<15} {area:.0f} sq ft")
        
        print("\n" + "=" * 60)


if __name__ == "__main__":
    run_tests()
