export type Dish = {
  id: string;
  dish_id: string;
  restaurant_id: string;
  restaurant_name: string;
  name: string;
  veg_type: string;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  rating: number;
  eta_minutes: number;
  eligible: boolean;
  reason: string | null;
};
export type Restaurant = {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  rating: number;
  is_open: boolean;
  dishes: Dish[];
  matching_dishes: number;
  eta_minutes: number;
};
export type CartItem = {
  dish_id: string;
  name: string;
  restaurant_id: string;
  quantity: number;
  unit_price: number;
  subtotal: number;
  veg_type: string;
  allergens: string[];
  eligible: boolean;
  reason: string | null;
  spice_level: number;
};
export type Cart = {
  sharing_until?: string | null;
  cart_id: string;
  revision: number;
  restaurant_id: string | null;
  restaurant_name: string | null;
  items: CartItem[];
  total: number;
  eta_minutes: number | null;
  eta_is_approximate: boolean;
  warnings: string[];
  eligible: boolean;
  constraints: Record<string, unknown>;
};
export type Preview = Cart & {
  confirmation_id: string;
  expires_at: string;
  requires_high_value_confirmation: boolean;
  address: string;
  city: string;
  profile_revision: number;
  stage?: string;
};
export type Order = {
  order_id: string;
  id: string;
  restaurant_id: string;
  restaurant_name: string;
  status: string;
  total: number;
  eta_minutes: number;
  eta_is_approximate: boolean;
  address: string;
  placed_at: string;
  items: {
    dish_id: string;
    name: string;
    quantity: number;
    unit_price: number;
    allergens: string[];
    veg_type: string;
  }[];
  timeline: { id: number; status: string; occurred_at: string }[];
};
export type Edit = {
  dish_id?: string;
  quantity?: number;
  operation?: "add" | "set" | "remove" | "replace" | "clear";
  replace_dish_id?: string;
};
export const money = (v: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(v);
