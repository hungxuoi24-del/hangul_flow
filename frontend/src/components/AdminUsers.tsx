/** Phần quản trị tài khoản — chỉ hiển thị với admin.
 *
 * Tạo tài khoản mới, khóa/mở khóa, đặt lại mật khẩu.
 */
import { useCallback, useEffect, useState } from "react";
import { api, type AdminUserOut } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Badge, Button, Card, ErrorBanner, Input, Label, Modal, SuccessBanner, Spinner } from "../components/ui";

function AdminUsers() {
  const [users, setUsers] = useState<AdminUserOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const { user: me } = useAuth();

  // Biểu mẫu tạo mới
  const [newUsername, setNewUsername] = useState("");
  const [newDisplayName, setNewDisplayName] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    api
      .get<AdminUserOut[]>("/admin/users")
      .then(setUsers)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(load, [load]);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    if (newPassword.length < 8) {
      setFormError("Mật khẩu phải có ít nhất 8 ký tự.");
      return;
    }
    setCreating(true);
    try {
      await api.post("/admin/users", {
        username: newUsername.trim(),
        display_name: newDisplayName.trim(),
        password: newPassword,
      });
      setShowCreate(false);
      setNewUsername("");
      setNewDisplayName("");
      setNewPassword("");
      setNotice(`Đã tạo tài khoản. Hãy ghi lại mật khẩu đã đặt và chia sẻ cho người dùng.`);
      load();
    } catch (err) {
      setFormError((err as Error).message);
    } finally {
      setCreating(false);
    }
  };

  const toggleActive = async (u: AdminUserOut) => {
    try {
      await api.patch(`/admin/users/${u.id}`, { is_active: !u.is_active });
      load();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const resetPassword = async (u: AdminUserOut) => {
    const newPassword = window.prompt(`Đặt mật khẩu mới cho "${u.username}" (tối thiểu 8 ký tự):`);
    if (!newPassword) return;
    if (newPassword.length < 8) {
      setError("Mật khẩu phải có ít nhất 8 ký tự.");
      return;
    }
    try {
      await api.patch(`/admin/users/${u.id}`, { new_password: newPassword });
      setNotice(`Đã đặt lại mật khẩu cho ${u.username}. Người dùng cần đăng nhập lại.`);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  if (loading) return <Spinner label="Đang tải danh sách tài khoản..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  return (
    <Card className="space-y-3 px-5 py-5">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold text-neutral-900">Quản trị tài khoản</h2>
        <Button size="sm" onClick={() => setShowCreate(true)}>
          Tạo tài khoản
        </Button>
      </div>
      {notice && <SuccessBanner message={notice} />}

      <ul className="divide-y divide-neutral-100">
        {users.map((u) => (
          <li key={u.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <div className="min-w-0">
              <div className="flex items-center gap-2 text-sm font-medium text-neutral-900">
                {u.username}
                {u.is_admin && <Badge tone="primary">Quản trị</Badge>}
                {!u.is_active && <Badge tone="danger">Đã khóa</Badge>}
                {me?.id === u.id && <Badge>Bạn</Badge>}
              </div>
              <div className="text-xs text-neutral-400">{u.display_name}</div>
            </div>
            {me?.id !== u.id && (
              <div className="flex gap-1.5">
                <Button size="sm" variant="secondary" onClick={() => void resetPassword(u)}>
                  Đặt lại mật khẩu
                </Button>
                <Button size="sm" variant={u.is_active ? "danger" : "primary"} onClick={() => void toggleActive(u)}>
                  {u.is_active ? "Khóa" : "Mở khóa"}
                </Button>
              </div>
            )}
          </li>
        ))}
      </ul>

      <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Tạo tài khoản mới">
        <form onSubmit={create} className="space-y-3">
          {formError && <ErrorBanner message={formError} />}
          <div>
            <Label htmlFor="adm-username">Tên đăng nhập *</Label>
            <Input id="adm-username" value={newUsername} onChange={(e) => setNewUsername(e.target.value)} placeholder="vd: hocsinh01" autoFocus />
          </div>
          <div>
            <Label htmlFor="adm-display">Tên hiển thị</Label>
            <Input id="adm-display" value={newDisplayName} onChange={(e) => setNewDisplayName(e.target.value)} placeholder="vd: Nguyễn Văn A" />
          </div>
          <div>
            <Label htmlFor="adm-password">Mật khẩu (tối thiểu 8 ký tự) *</Label>
            <Input id="adm-password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="Ghi lại mật khẩu để chia sẻ" />
          </div>
          <div className="flex justify-end gap-2 pt-1">
            <Button type="button" variant="secondary" onClick={() => setShowCreate(false)}>
              Hủy
            </Button>
            <Button type="submit" disabled={creating}>
              {creating ? "Đang tạo..." : "Tạo tài khoản"}
            </Button>
          </div>
        </form>
      </Modal>
    </Card>
  );
}

export default AdminUsers;
