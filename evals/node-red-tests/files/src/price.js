const GROUP_SIZE = 5;
const GROUP_DISCOUNT_PERCENT = 10;

/** Returns what a group pays, in pesewas. The rules are in the README. */
export function groupPrice(pricePerPerson, people) {
  const total = pricePerPerson * people;
  if (people > GROUP_SIZE) {
    return Math.floor((total * (100 - GROUP_DISCOUNT_PERCENT)) / 100);
  }
  return total;
}
