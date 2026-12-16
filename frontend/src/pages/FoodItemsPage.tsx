import React, { useEffect, useState } from "react";
import { Plus, Search, Edit2, Trash2, X } from "lucide-react";
import { api } from "../services/api";
import { FoodItem } from "../types";
import { useToast } from "../components/ToastContext";
import { PageIntro } from "../components/ui";

const EMPTY_FORM = {
  item_code: "",
  name: "",
  category: "Main Course",
  meal_slot: "Lunch",
  selling_price: 80,
  preparation_cost: 40,
  price_band: "Standard",
  shelf_life_hours: 4,
  perishability: "High",
  min_prep_qty: 10,
  max_prep_capacity: 150,
  is_active: true,
};

export const FoodItemsPage: React.FC = () => {
  const [items, setItems] = useState<FoodItem[]>([]);
  const [search, setSearch] = useState("");
  const [slotFilter, setSlotFilter] = useState("");
  const [showInactive, setShowInactive] = useState(false);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState<any>(EMPTY_FORM);
  const { addToast } = useToast();

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.listFoodItems({
        search: search || undefined,
        meal_slot: slotFilter || undefined,
        active_only: showInactive ? undefined : true,
      });
      setItems(res);
    } catch (e: any) {
      addToast(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [search, slotFilter, showInactive]);

  const openCreate = () => {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setModalOpen(true);
  };

  const openEdit = (it: FoodItem) => {
    setEditingId(it.id);
    setForm({ ...it });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const itemCode = String(form.item_code || "").trim();
    const name = String(form.name || "").trim();
    const category = String(form.category || "").trim();
    const sellingPrice = Number(form.selling_price);
    const prepCost = Number(form.preparation_cost);
    const shelfLife = Number(form.shelf_life_hours);
    const minPrep = Number(form.min_prep_qty);
    const maxCap = Number(form.max_prep_capacity);

    if (!editingId && itemCode.length < 2) {
      addToast("Item Code must be at least 2 characters.", "error");
      return;
    }
    if (name.length < 2) {
      addToast("Item Name must be at least 2 characters.", "error");
      return;
    }
    if (category.length < 2) {
      addToast("Category must be at least 2 characters.", "error");
      return;
    }
    if (!(sellingPrice > 0) || !(prepCost > 0)) {
      addToast("Selling Price and Prep Cost must be greater than 0.", "error");
      return;
    }
    if (prepCost >= sellingPrice) {
      addToast("Prep Cost must be less than Selling Price.", "error");
      return;
    }
    if (!(shelfLife > 0 && shelfLife <= 72)) {
      addToast("Shelf Life must be between 0.1 and 72 hours.", "error");
      return;
    }
    if (minPrep < 0 || maxCap < 1 || minPrep > maxCap) {
      addToast("Min Prep Qty must be 0 or more and cannot exceed Max Capacity.", "error");
      return;
    }

    try {
      if (editingId) {
        await api.updateFoodItem(editingId, {
          name,
          category,
          meal_slot: form.meal_slot,
          selling_price: sellingPrice,
          preparation_cost: prepCost,
          price_band: form.price_band,
          shelf_life_hours: shelfLife,
          perishability: form.perishability,
          min_prep_qty: minPrep,
          max_prep_capacity: maxCap,
          is_active: Boolean(form.is_active),
        });
        addToast(`Updated ${name}`);
      } else {
        await api.createFoodItem({
          ...form,
          item_code: itemCode,
          name,
          category,
          selling_price: sellingPrice,
          preparation_cost: prepCost,
          shelf_life_hours: shelfLife,
          min_prep_qty: minPrep,
          max_prep_capacity: maxCap,
        });
        addToast(`Added ${name}`);
      }
      setModalOpen(false);
      load();
    } catch (e: any) {
      addToast(e.message, "error");
    }
  };

  const handleDelete = async (it: FoodItem) => {
    if (!window.confirm(`Delete "${it.name}" (${it.item_code})?`)) return;
    try {
      await api.deleteFoodItem(it.id, true);
      addToast(`Deleted ${it.name}`, "warning");
      load();
    } catch (e: any) {
      const msg = String(e?.message || "");
      if (msg.toLowerCase().includes("historical records") || msg.toLowerCase().includes("deactivated")) {
        try {
          await api.deleteFoodItem(it.id, false);
          addToast(`Deactivated ${it.name} (has past records)`, "warning");
          load();
          return;
        } catch (fallbackErr: any) {
          addToast(fallbackErr?.message || "Failed to deactivate item", "error");
          return;
        }
      }
      addToast(msg || "Failed to delete item", "error");
    }
  };

  return (
    <div className="space-y-5">
      <PageIntro
        title="Food Inventory"
        description="Manage your menu dishes, selling prices, cooking costs, shelf life, and kitchen capacity."
      />
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative">
            <Search className="h-4 w-4 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              placeholder="Search items or codes..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9 pr-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-transparent text-sm w-60"
            />
          </div>
          <select
            value={slotFilter}
            onChange={(e) => setSlotFilter(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
          >
            <option value="">All Meal Slots</option>
            <option value="Breakfast">Breakfast</option>
            <option value="Lunch">Lunch</option>
            <option value="Snacks">Snacks</option>
            <option value="Dinner">Dinner</option>
          </select>
          <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={showInactive}
              onChange={(e) => setShowInactive(e.target.checked)}
              className="rounded border-slate-300 text-[#16A34A] focus:ring-[#16A34A]"
            />
            Show Inactive
          </label>
        </div>

        <button
          onClick={openCreate}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-sm font-medium"
        >
          <Plus className="h-4 w-4" /> Add Food Item
        </button>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-[#64748B] uppercase">
              <tr>
                <th className="px-4 py-3 text-left">Code</th>
                <th className="px-4 py-3 text-left">Item Name</th>
                <th className="px-4 py-3 text-left">Meal Slot</th>
                <th className="px-4 py-3 text-right">Sell / Prep (₹)</th>
                <th className="px-4 py-3 text-left">Shelf Life</th>
                <th className="px-4 py-3 text-left">Perishability</th>
                <th className="px-4 py-3 text-right">Min–Max Cap</th>
                <th className="px-4 py-3 text-left">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {loading ? (
                <tr>
                  <td colSpan={9} className="p-8 text-center text-[#64748B]">Loading menu items...</td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={9} className="p-8 text-center text-[#64748B]">No food items match your filter.</td>
                </tr>
              ) : (
                items.map((it) => (
                  <tr key={it.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/30">
                    <td className="px-4 py-3 font-mono text-xs">{it.item_code}</td>
                    <td className="px-4 py-3">
                      <div className="font-semibold">{it.name}</div>
                      <div className="text-xs text-[#64748B]">{it.category} · {it.price_band}</div>
                    </td>
                    <td className="px-4 py-3">{it.meal_slot}</td>
                    <td className="px-4 py-3 text-right">
                      <span className="font-semibold">₹{it.selling_price}</span>{" "}
                      <span className="text-xs text-[#64748B]">/ ₹{it.preparation_cost}</span>
                    </td>
                    <td className="px-4 py-3">{it.shelf_life_hours}h</td>
                    <td className="px-4 py-3">
                      <span
                        className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                          it.perishability === "High"
                            ? "bg-red-100 text-red-800"
                            : it.perishability === "Medium"
                            ? "bg-amber-100 text-amber-800"
                            : "bg-emerald-100 text-emerald-800"
                        }`}
                      >
                        {it.perishability}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-xs">
                      {it.min_prep_qty}–{it.max_prep_capacity}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                          it.is_active ? "bg-emerald-100 text-emerald-800" : "bg-slate-200 text-slate-600"
                        }`}
                      >
                        {it.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          onClick={() => openEdit(it)}
                          className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600"
                          title="Edit"
                        >
                          <Edit2 className="h-4 w-4" />
                        </button>
                        {it.is_active && (
                          <button
                            onClick={() => handleDelete(it)}
                            className="p-1.5 rounded hover:bg-red-50 text-red-600"
                            title="Delete"
                            aria-label={`Delete ${it.name}`}
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-2xl max-w-lg w-full p-6 shadow-xl border border-slate-200 dark:border-slate-800">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-semibold">{editingId ? "Edit Food Item" : "Add New Food Item"}</h2>
              <button onClick={() => setModalOpen(false)} className="text-slate-400 hover:text-slate-600">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleSave} className="grid grid-cols-2 gap-3 text-sm">
              <div>
                <label className="block text-xs font-medium mb-1">Item Code</label>
                <input
                  required
                  minLength={2}
                  maxLength={32}
                  disabled={Boolean(editingId)}
                  value={form.item_code}
                  onChange={(e) => setForm({ ...form, item_code: e.target.value })}
                  placeholder="ITEM-009"
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Item Name</label>
                <input
                  required
                  minLength={2}
                  maxLength={120}
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  placeholder="Chole Bhature"
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Category</label>
                <input
                  required
                  minLength={2}
                  maxLength={64}
                  value={form.category}
                  onChange={(e) => setForm({ ...form, category: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Meal Slot</label>
                <select
                  value={form.meal_slot}
                  onChange={(e) => setForm({ ...form, meal_slot: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                >
                  <option value="Breakfast">Breakfast</option>
                  <option value="Lunch">Lunch</option>
                  <option value="Snacks">Snacks</option>
                  <option value="Dinner">Dinner</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Selling Price (₹)</label>
                <input
                  type="number"
                  min="0.01"
                  step="any"
                  required
                  value={form.selling_price}
                  onChange={(e) => setForm({ ...form, selling_price: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Prep Cost (₹)</label>
                <input
                  type="number"
                  min="0.01"
                  step="any"
                  required
                  value={form.preparation_cost}
                  onChange={(e) => setForm({ ...form, preparation_cost: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Shelf Life (hours)</label>
                <input
                  type="number"
                  min="0.1"
                  max="72"
                  step="any"
                  required
                  value={form.shelf_life_hours}
                  onChange={(e) => setForm({ ...form, shelf_life_hours: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Perishability</label>
                <select
                  value={form.perishability}
                  onChange={(e) => setForm({ ...form, perishability: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
                >
                  <option value="High">High</option>
                  <option value="Medium">Medium</option>
                  <option value="Low">Low</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Min Prep Qty</label>
                <input
                  type="number"
                  min="0"
                  required
                  value={form.min_prep_qty}
                  onChange={(e) => setForm({ ...form, min_prep_qty: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Max Capacity</label>
                <input
                  type="number"
                  min="1"
                  required
                  value={form.max_prep_capacity}
                  onChange={(e) => setForm({ ...form, max_prep_capacity: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                />
              </div>
              {editingId && (
                <div className="col-span-2 flex items-center gap-2 pt-1">
                  <input
                    id="food-item-active"
                    type="checkbox"
                    checked={Boolean(form.is_active)}
                    onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
                  />
                  <label htmlFor="food-item-active" className="text-xs font-medium">
                    Active on menu (included in daily prep forecasts)
                  </label>
                </div>
              )}
              <div className="col-span-2 flex justify-end gap-2 mt-3">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="px-4 py-2 rounded-lg border border-slate-300 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-lg bg-[#16A34A] text-white text-sm font-medium"
                >
                  {editingId ? "Save Changes" : "Create Item"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
