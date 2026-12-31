export function ratingText(averageRating: number | null, ratingCount: number): string {
  if (averageRating === null) {
    return "No ratings yet";
  }
  return `${averageRating} (${ratingCount} ${ratingCount === 1 ? "rating" : "ratings"})`;
}
