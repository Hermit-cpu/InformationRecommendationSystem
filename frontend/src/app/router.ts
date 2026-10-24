import { createRouter, createWebHistory } from "vue-router";
import ArticlePage from "../pages/reader/ArticlePage.vue";
import HomePage from "../pages/reader/HomePage.vue";
import DiscoverPage from "../pages/reader/DiscoverPage.vue";
import NotFoundPage from "../pages/reader/NotFoundPage.vue";
import { useReaderStore } from "../stores/reader";

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior(to, from, savedPosition) {
    if (to.path === from.path) return false;
    if (to.name === "home" || to.name === "discover") {
      const reader = useReaderStore();
      const top =
        to.name === "home"
          ? reader.homeScrollPosition(to.fullPath)
          : reader.catalogScrollPosition(to.fullPath);
      return { ...(savedPosition ?? { left: 0, top }), behavior: "instant" };
    }
    return savedPosition ?? { top: 0 };
  },
  routes: [
    {
      path: "/",
      name: "home",
      component: HomePage,
    },
    {
      path: "/discover",
      name: "discover",
      component: DiscoverPage,
    },
    {
      path: "/articles/:articleId",
      name: "article",
      component: ArticlePage,
    },
    {
      path: "/:pathMatch(.*)*",
      name: "not-found",
      component: NotFoundPage,
    },
  ],
});

export default router;
