"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { FolderTree, Plus, Trash2, Edit3, Briefcase, ArrowRight, Check, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { api } from "@/lib/api";
import { Folder } from "@/types";

export default function FoldersPage() {
  const [folders, setFolders] = useState<Folder[]>([]);
  const [name, setName] = useState("");
  const [color, setColor] = useState("#3B82F6");
  const [description, setDescription] = useState("");
  const [loading, setLoading] = useState(false);

  // Inline rename state
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editingName, setEditingName] = useState("");

  const loadFolders = async () => {
    try {
      const data = await api.getFolders();
      setFolders(data);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    loadFolders();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setLoading(true);
    try {
      await api.createFolder(name.trim(), color, description.trim() || undefined);
      setName("");
      setDescription("");
      loadFolders();
    } catch (err) {
      alert("Failed to create folder.");
    } finally {
      setLoading(false);
    }
  };

  const startEditing = (folder: Folder) => {
    setEditingId(folder.id);
    setEditingName(folder.name);
  };

  const saveRename = async (id: number) => {
    if (!editingName.trim()) return;
    try {
      await api.renameFolder(id, editingName.trim());
      setEditingId(null);
      loadFolders();
    } catch (err) {
      alert("Failed to rename folder.");
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Are you sure you want to delete this folder? (Jobs inside will not be deleted)")) return;
    try {
      await api.deleteFolder(id);
      loadFolders();
    } catch (err) {
      alert("Failed to delete folder.");
    }
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white flex items-center gap-2">
          <FolderTree className="h-6 w-6 text-blue-600" />
          Job Organization Folders
        </h2>
        <p className="text-sm text-slate-500 mt-0.5">
          Group, bookmark, and export positions organized by custom folders.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Create Folder Form */}
        <Card className="border-slate-200 dark:border-slate-800 shadow-sm md:col-span-1 h-fit">
          <CardHeader>
            <CardTitle className="text-base font-bold">Create New Folder</CardTitle>
            <CardDescription className="text-xs">Add a custom folder for bookmarking</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreate} className="space-y-4 text-xs">
              <div className="space-y-1">
                <label className="font-semibold text-slate-700 dark:text-slate-300">Folder Name</label>
                <Input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. ⭐ Priority Tax Roles 2026"
                  required
                />
              </div>

              <div className="space-y-1">
                <label className="font-semibold text-slate-700 dark:text-slate-300">Badge Color</label>
                <div className="flex items-center gap-2">
                  <input
                    type="color"
                    value={color}
                    onChange={(e) => setColor(e.target.value)}
                    className="h-8 w-12 rounded cursor-pointer border p-0.5"
                  />
                  <span className="font-mono text-xs">{color}</span>
                </div>
              </div>

              <div className="space-y-1">
                <label className="font-semibold text-slate-700 dark:text-slate-300">Description (Optional)</label>
                <Input
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Short note or criteria..."
                />
              </div>

              <Button type="submit" disabled={loading} className="w-full gap-2 bg-blue-600 hover:bg-blue-700 text-white mt-2">
                <Plus className="h-4 w-4" />
                {loading ? "Creating..." : "Create Folder"}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Existing Folders List */}
        <div className="md:col-span-2 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {folders.map((folder) => {
              const isEditing = editingId === folder.id;
              return (
                <Card
                  key={folder.id}
                  className="border-slate-200 dark:border-slate-800 shadow-sm hover:shadow-md transition-shadow relative overflow-hidden flex flex-col justify-between"
                >
                  <div
                    className="absolute top-0 left-0 right-0 h-1.5"
                    style={{ backgroundColor: folder.color || "#3B82F6" }}
                  />
                  <CardHeader className="pb-3 pt-5">
                    <div className="flex items-start justify-between gap-2">
                      {isEditing ? (
                        <div className="flex items-center gap-1.5 w-full">
                          <Input
                            value={editingName}
                            onChange={(e) => setEditingName(e.target.value)}
                            className="h-8 text-sm"
                            autoFocus
                          />
                          <Button
                            size="sm"
                            onClick={() => saveRename(folder.id)}
                            className="h-8 w-8 p-0 bg-emerald-600 hover:bg-emerald-700 text-white"
                          >
                            <Check className="h-4 w-4" />
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => setEditingId(null)}
                            className="h-8 w-8 p-0"
                          >
                            <X className="h-4 w-4" />
                          </Button>
                        </div>
                      ) : (
                        <div className="space-y-1">
                          <CardTitle className="text-base font-bold flex items-center gap-2">
                            <span>{folder.name}</span>
                          </CardTitle>
                          {folder.description && (
                            <p className="text-xs text-slate-500 line-clamp-2">
                              {folder.description}
                            </p>
                          )}
                        </div>
                      )}

                      {!isEditing && (
                        <div className="flex items-center gap-1">
                          <button
                            onClick={() => startEditing(folder)}
                            className="text-slate-400 hover:text-blue-600 p-1 rounded"
                            title="Rename folder"
                          >
                            <Edit3 className="h-3.5 w-3.5" />
                          </button>
                          <button
                            onClick={() => handleDelete(folder.id)}
                            className="text-slate-400 hover:text-red-600 p-1 rounded"
                            title="Delete folder"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      )}
                    </div>
                  </CardHeader>
                  <CardContent className="pt-0 flex items-center justify-between">
                    <div className="flex items-center gap-1.5 text-xs text-slate-500 font-medium">
                      <Briefcase className="h-3.5 w-3.5 text-slate-400" />
                      <span>{folder.job_count || 0} jobs</span>
                    </div>

                    <Link href={`/folders/${folder.id}`}>
                      <Button variant="outline" size="sm" className="text-xs h-8 gap-1 hover:bg-blue-50 hover:text-blue-600">
                        View Jobs <ArrowRight className="h-3.5 w-3.5" />
                      </Button>
                    </Link>
                  </CardContent>
                </Card>
              );
            })}
          </div>

          {folders.length === 0 && (
            <div className="p-12 text-center border-2 border-dashed border-slate-200 dark:border-slate-800 rounded-lg text-slate-400 text-sm">
              No folders created yet. Use the form to organize your jobs.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
