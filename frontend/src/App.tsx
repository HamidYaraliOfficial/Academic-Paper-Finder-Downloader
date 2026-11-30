import { Navigate, Route, Routes } from 'react-router-dom';
import MainLayout from '@/layouts/MainLayout';
import DashboardPage from '@/pages/DashboardPage';
import NewProjectPage from '@/pages/NewProjectPage';
import ProjectsPage from '@/pages/ProjectsPage';
import ImportReferencesPage from '@/pages/ImportReferencesPage';
import ReferenceLibraryPage from '@/pages/ReferenceLibraryPage';
import SearchEnginePage from '@/pages/SearchEnginePage';
import DownloadManagerPage from '@/pages/DownloadManagerPage';
import DownloadHistoryPage from '@/pages/DownloadHistoryPage';
import ReportsAnalyticsPage from '@/pages/ReportsAnalyticsPage';
import LocalLibraryPage from '@/pages/LocalLibraryPage';
import CustomSourcesPage from '@/pages/CustomSourcesPage';
import SettingsPage from '@/pages/SettingsPage';
import HelpDocumentationPage from '@/pages/HelpDocumentationPage';
import NotFoundPage from '@/pages/NotFoundPage';

export default function App() {
  return (
    <Routes>
      <Route element={<MainLayout />}>
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/projects" element={<ProjectsPage />} />
        <Route path="/projects/new" element={<NewProjectPage />} />
        <Route path="/import" element={<ImportReferencesPage />} />
        <Route path="/references" element={<ReferenceLibraryPage />} />
        <Route path="/search" element={<SearchEnginePage />} />
        <Route path="/downloads" element={<DownloadManagerPage />} />
        <Route path="/downloads/history" element={<DownloadHistoryPage />} />
        <Route path="/reports" element={<ReportsAnalyticsPage />} />
        <Route path="/library" element={<LocalLibraryPage />} />
        <Route path="/sources" element={<CustomSourcesPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/help" element={<HelpDocumentationPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
