"use client";

import { useEffect, useState } from "react";
import { Layers, Plus, Trash2, FolderPlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { Category } from "@/types";

export default function CategoriesPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [catName, setCatName] = useState("");
  const [subName, setSubName] = useState("");
  const [selectedCatId, setSelectedCatId] = useState<number | null>(null);

  const loadCategories = async () => {
    try {
      const data = await api.getCategories();
      setCategories(data);
      if (data.length > 0 && !selectedCatId) {
        setSelectedCatId(data[0].id);
      }
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    loadCategories();
  }, []);

  const handleCreateCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!catName.trim()) return;
    try {
      await api.createCategory(catName.trim());
      setCatName("");
      loadCategories();
    } catch (err) {
      alert("Failed to create category.");
    }
  };

  const handleCreateSubcategory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!subName.trim() || !selectedCatId) return;
    try {
      await api.createSubcategory(selectedCatId, subName.trim());
      setSubName("");
      loadCategories();
    } catch (err) {
      alert("Failed to create subcategory.");
    }
  };

  const handleDeleteCategory = async (id: number) => {
    if (!confirm("Are you sure? This will delete all associated subcategories.")) return;
    try {
      await api.deleteCategory(id);
      loadCategories();
    } catch (err) {
      alert("Failed to delete category.");
    }
  };

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
          <Layers className="h-6 w-6 text-blue-600" />
          Hierarchical Job Categories
        </h2>
        <p className="text-sm text-slate-500 mt-0.5">
          Organize positions into primary sectors and specialized subcategories (e.g. Engineering -&gt; Backend, Tax -&gt; Corporate Tax).
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Create Forms */}
        <div className="space-y-6 md:col-span-1">
          {/* Create Category */}
          <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-bold">Add Primary Category</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleCreateCategory} className="space-y-3">
                <Input
                  value={catName}
                  onChange={(e) => setCatName(e.target.value)}
                  placeholder="e.g. Engineering, Finance, Legal"
                  className="text-xs h-9"
                  required
                />
                <Button type="submit" size="sm" className="w-full gap-1.5 bg-blue-600 hover:bg-blue-700 text-xs">
                  <Plus className="h-3.5 w-3.5" /> Create Category
                </Button>
              </form>
            </CardContent>
          </Card>

          {/* Create Subcategory */}
          <Card className="border-slate-200 dark:border-slate-800 shadow-sm">
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-bold">Add Subcategory</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleCreateSubcategory} className="space-y-3">
                <select
                  value={selectedCatId || ""}
                  onChange={(e) => setSelectedCatId(Number(e.target.value))}
                  className="w-full h-9 px-3 text-xs bg-slate-50 dark:bg-slate-800 border rounded-md"
                  required
                >
                  <option value="">Select Parent Category</option>
                  {categories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>

                <Input
                  value={subName}
                  onChange={(e) => setSubName(e.target.value)}
                  placeholder="e.g. Backend, Data Platform, M&A"
                  className="text-xs h-9"
                  required
                />
                <Button
                  type="submit"
                  size="sm"
                  variant="secondary"
                  className="w-full gap-1.5 text-xs"
                >
                  <FolderPlus className="h-3.5 w-3.5" /> Add Subcategory
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>

        {/* Categories Hierarchy Display */}
        <div className="md:col-span-2 space-y-4">
          <h3 className="text-sm font-bold uppercase tracking-wider text-slate-400">
            Active Category Tree ({categories.length})
          </h3>

          {categories.length === 0 ? (
            <Card className="p-8 text-center text-slate-400 text-xs">
              No categories defined. Create a category to start organizing.
            </Card>
          ) : (
            <div className="space-y-3">
              {categories.map((cat) => (
                <Card key={cat.id} className="border-slate-200 dark:border-slate-800 shadow-sm p-4">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-sm text-slate-900 dark:text-white">{cat.name}</span>
                      <Badge variant="secondary" className="text-[10px]">
                        {cat.subcategories?.length || 0} subcategories
                      </Badge>
                    </div>

                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleDeleteCategory(cat.id)}
                      className="h-7 w-7 p-0 text-slate-400 hover:text-red-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>

                  {cat.subcategories && cat.subcategories.length > 0 && (
                    <div className="mt-3 pl-3 border-l-2 border-slate-200 dark:border-slate-700 flex flex-wrap gap-1.5">
                      {cat.subcategories.map((sub) => (
                        <span
                          key={sub.id}
                          className="px-2 py-0.5 rounded text-xs bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-medium"
                        >
                          {sub.name}
                        </span>
                      ))}
                    </div>
                  )}
                </Card>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
