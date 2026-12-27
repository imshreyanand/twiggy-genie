import type { Dish } from "./types";

const photos = import.meta.glob<string>("./assets/menu/*.webp", {
  eager: true,
  import: "default",
});
const byDish = new Map<string, string[]>();
for (const [path, url] of Object.entries(photos)) {
  const key = path
    .split("/")
    .pop()!
    .replace(/(-\d+)?\.webp$/, "");
  const variants = byDish.get(key) ?? [];
  variants.push(url);
  byDish.set(key, variants);
}

export function dishPhoto(name: string, id: string, used?: Set<string>) {
  const key = name
    .toLowerCase()
    .replace(/ \((combo|large|regular|special)\)$/, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/-$/, "");
  const variants = byDish.get(key);
  if (!variants) return undefined;
  const index = Number(id.match(/\d+$/)?.[0] ?? 0);
  const preferred = variants[index % variants.length];
  if (!used || !used.has(preferred)) return preferred;
  return variants.find((url) => !used.has(url)) ?? preferred;
}

export type PicturedDish = Dish & { photo?: string };

// Allocate alternate shots when two nearby items would share a thumbnail.
export function withPhotos(dishes: Dish[]): PicturedDish[] {
  const used = new Set<string>();
  return dishes.map((dish) => {
    const photo = dishPhoto(dish.name, dish.id, used);
    if (photo) used.add(photo);
    return { ...dish, photo };
  });
}

// Favor variety in the six preview slots while retaining the ranked first pick.
export function plateChoices(dishes: Dish[]) {
  const seen = new Set<string>();
  const choices: PicturedDish[] = [];
  const repeats: PicturedDish[] = [];
  for (const dish of withPhotos(dishes)) {
    const key = dish.photo ?? dish.name;
    if (seen.has(key)) repeats.push(dish);
    else {
      seen.add(key);
      choices.push(dish);
      if (choices.length === 6) break;
    }
  }
  return choices.concat(repeats).slice(0, 6);
}
