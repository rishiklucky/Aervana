import { Component } from 'react';
import { BrowserRouter } from 'react-router-dom';
import Button from './components/common/Button';
import Card from './components/common/Card';
import { AppSessionProvider } from './context/AppSessionContext';
import AppRouter from './router';

class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-surface flex items-center justify-center p-lg">
          <Card className="max-w-md w-full flex flex-col gap-md">
            <h1 className="font-headline text-headline-md text-on-surface">
              Something went wrong
            </h1>
            <p className="font-body text-body-md text-on-surface-variant">
              Please reload the page to return to Aervana cleanly.
            </p>
            <Button onClick={() => window.location.reload()}>Reload Aervana</Button>
          </Card>
        </div>
      );
    }
    return this.props.children;
  }
}

export default function App() {
  return (
    <ErrorBoundary>
      <AppSessionProvider>
        <BrowserRouter>
          <AppRouter />
        </BrowserRouter>
      </AppSessionProvider>
    </ErrorBoundary>
  );
}
