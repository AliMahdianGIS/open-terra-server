import { Outlet } from "react-router";

/** The app shell. The map fills the whole window, so there is no chrome around pages yet. */
const Layout = () => {
  return (
    <main className="relative h-full w-full">
      <Outlet />
    </main>
  );
};

export default Layout;
