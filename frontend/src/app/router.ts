import { createRouter, createWebHistory } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { useReaderStore } from "../stores/reader";
import AdminLayout from "./AdminLayout.vue";
import ReaderLayout from "./ReaderLayout.vue";
import ArticlePage from "../pages/reader/ArticlePage.vue";
import DiscoverPage from "../pages/reader/DiscoverPage.vue";
import FavoritesPage from "../pages/reader/FavoritesPage.vue";
import FeedbackPage from "../pages/reader/FeedbackPage.vue";
import ForbiddenPage from "../pages/reader/ForbiddenPage.vue";
import HistoryPage from "../pages/reader/HistoryPage.vue";
import HomePage from "../pages/reader/HomePage.vue";
import InterestsPage from "../pages/reader/InterestsPage.vue";
import MePage from "../pages/reader/MePage.vue";
import ModelConfigPage from "../pages/reader/ModelConfigPage.vue";
import NotesPage from "../pages/reader/NotesPage.vue";
import NotFoundPage from "../pages/reader/NotFoundPage.vue";

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior(to, from, savedPosition) {
    if (to.path === from.path) return false;
    if (
      to.name === "home" ||
      to.name === "discover" ||
      to.name === "favorites" ||
      to.name === "notes" ||
      to.name === "history"
    ) {
      const reader = useReaderStore();
      const top =
        to.name === "home"
          ? reader.homeScrollPosition(to.fullPath)
          : to.name === "discover"
            ? reader.catalogScrollPosition(to.fullPath)
            : reader.libraryScrollPosition(to.fullPath);
      return { ...(savedPosition ?? { left: 0, top }), behavior: "instant" };
    }
    return savedPosition ?? { top: 0 };
  },
  routes: [
    {
      path: "/login",
      name: "login",
      component: () => import("../pages/reader/LoginPage.vue"),
      meta: { public: true },
    },
    {
      path: "/",
      component: ReaderLayout,
      children: [
        { path: "", name: "home", component: HomePage },
        { path: "discover", name: "discover", component: DiscoverPage },
        {
          path: "articles/:articleId",
          name: "article",
          component: ArticlePage,
        },
        { path: "favorites", name: "favorites", component: FavoritesPage },
        { path: "notes", name: "notes", component: NotesPage },
        { path: "me", name: "me", component: MePage },
        { path: "me/history", name: "history", component: HistoryPage },
        {
          path: "settings/interests",
          name: "interests",
          component: InterestsPage,
        },
        {
          path: "settings/feedback",
          name: "feedback",
          component: FeedbackPage,
        },
        {
          path: "settings/model",
          name: "model",
          component: ModelConfigPage,
        },
        {
          path: "forbidden",
          name: "forbidden",
          component: ForbiddenPage,
        },
        {
          path: ":pathMatch(.*)*",
          name: "not-found",
          component: NotFoundPage,
        },
      ],
    },
    {
      path: "/admin",
      component: AdminLayout,
      meta: { admin: true },
      children: [
        {
          path: "",
          name: "admin-overview",
          component: () => import("../pages/admin/AdminOverviewPage.vue"),
        },
        {
          path: "sources",
          name: "admin-sources",
          component: () => import("../pages/admin/AdminSourcesPage.vue"),
        },
        {
          path: "articles",
          name: "admin-articles",
          component: () => import("../pages/admin/AdminArticlesPage.vue"),
        },
        {
          path: "data-quality",
          name: "admin-quality",
          component: () => import("../pages/admin/AdminQualityPage.vue"),
        },
        {
          path: "recommendation",
          name: "admin-strategy",
          component: () => import("../pages/admin/AdminStrategyPage.vue"),
        },
        {
          path: "world",
          name: "admin-world",
          component: () => import("../pages/admin/AdminWorldPage.vue"),
        },
        {
          path: "datasets",
          name: "admin-datasets",
          component: () => import("../pages/admin/AdminDatasetsPage.vue"),
        },
        {
          path: "experiments",
          name: "admin-experiments",
          component: () => import("../pages/admin/AdminExperimentsPage.vue"),
        },
        {
          path: "experiment-results",
          name: "admin-results",
          component: () => import("../pages/admin/AdminResultsPage.vue"),
        },
        {
          path: "jobs",
          name: "admin-jobs",
          component: () => import("../pages/admin/AdminJobsPage.vue"),
        },
        {
          path: "accounts",
          name: "admin-accounts",
          component: () => import("../pages/admin/AdminAccountsPage.vue"),
        },
        {
          path: "translation",
          name: "admin-translation",
          component: () => import("../pages/admin/AdminTranslationPage.vue"),
        },
        {
          path: ":pathMatch(.*)*",
          name: "admin-not-found",
          component: NotFoundPage,
        },
      ],
    },
  ],
});

router.beforeEach(async (to) => {
  const auth = useAuthStore();
  await auth.initialize();

  if (to.meta.public) return true;
  if (!auth.authenticated) {
    return { name: "login", query: { returnTo: to.fullPath } };
  }
  if (to.matched.some((record) => record.meta.admin) && !auth.isAdmin) {
    return { name: "forbidden" };
  }
  return true;
});

export default router;
