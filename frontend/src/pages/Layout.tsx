import { Outlet } from "react-router";

/** The app shell. Pages fill the whole window and bring their own chrome. */
const Layout = () => {
  return (
    <main className="relative h-full w-full">
      <Outlet />
    </main>
  );
};

export default Layout;
