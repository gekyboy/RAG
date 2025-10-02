'use client'

import { useState, useEffect } from 'react'
import dynamic from 'next/dynamic'
import { Maximize2, Download, RefreshCw } from 'lucide-react'
import { getVisualizationData } from '@/lib/dashboard-api'

// Dynamic import for Plotly to avoid SSR issues
const Plot = dynamic(() => import('react-plotly.js'), { ssr: false })

type Method = 'tsne' | 'umap' | 'pca'
type Dimension = '2d' | '3d'

export default function VisualizationPage() {
  const [method, setMethod] = useState<Method>('tsne')
  const [dimension, setDimension] = useState<Dimension>('2d')
  const [query, setQuery] = useState('')
  const [queryInput, setQueryInput] = useState('')
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [hoveredDoc, setHoveredDoc] = useState<any>(null)

  useEffect(() => {
    fetchVisualization()
  }, [method])

  const fetchVisualization = async () => {
    setLoading(true)
    try {
      const vizData = await getVisualizationData(method, query || undefined)
      setData(vizData)
    } catch (error) {
      console.error('Failed to fetch visualization:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleQuerySubmit = () => {
    setQuery(queryInput)
    fetchVisualization()
  }

  const prepareData = (): any[] => {
    if (!data || !data.documents || !Array.isArray(data.documents)) return []

    const is3d = dimension === '3d'
    const clusters = new Set(data.documents.map((d: any) => d.cluster ?? 0))
    const colors = [
      '#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6',
      '#ec4899', '#14b8a6', '#f97316', '#06b6d4', '#84cc16'
    ]

    const traces: any[] = Array.from(clusters).map((cluster: any) => {
      const docs = data.documents.filter((d: any) => (d.cluster ?? 0) === cluster)

      return {
        x: docs.map((d: any) => d.coords[0]),
        y: docs.map((d: any) => d.coords[1]),
        z: is3d ? docs.map((d: any) => d.coords[2] || 0) : undefined,
        mode: 'markers',
        type: is3d ? 'scatter3d' : 'scatter',
        name: `Cluster ${cluster}`,
        text: docs.map((d: any) => d.text.substring(0, 100) + '...'),
        hovertemplate: '<b>%{text}</b><extra></extra>',
        marker: {
          size: 8,
          color: colors[cluster % colors.length],
          opacity: 0.7,
          line: {
            color: 'white',
            width: 1,
          },
        },
      }
    })

    // Add query point if exists
    if (data.query_point) {
      traces.push({
        x: [data.query_point.coords[0]],
        y: [data.query_point.coords[1]],
        z: is3d ? [data.query_point.coords[2] || 0] : undefined,
        mode: 'markers',
        type: is3d ? 'scatter3d' : 'scatter',
        name: 'Query',
        text: [data.query_point.text],
        hovertemplate: '<b>Query: %{text}</b><extra></extra>',
        marker: {
          size: 15,
          color: '#ef4444',
          line: {
            color: 'white',
            width: 2,
          },
        } as any,
      })
    }

    return traces
  }

  const downloadPlot = () => {
    const plotElement = document.querySelector('.js-plotly-plot')
    if (plotElement) {
      // @ts-ignore
      window.Plotly?.downloadImage(plotElement, {
        format: 'png',
        width: 1920,
        height: 1080,
        filename: `rag_embeddings_${method}_${dimension}`,
      })
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-foreground">Document Embeddings</h1>
          <p className="text-muted-foreground mt-1">
            Visualize document embeddings in 2D/3D space
          </p>
        </div>
      </div>

      {/* Controls */}
      <div className="rounded-lg border border-border bg-card p-6">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {/* Method selector */}
          <div>
            <label className="block text-sm font-medium mb-2">Method</label>
            <select
              value={method}
              onChange={(e) => setMethod(e.target.value as Method)}
              className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
            >
              <option value="tsne">t-SNE</option>
              <option value="umap">UMAP</option>
              <option value="pca">PCA</option>
            </select>
          </div>

          {/* Dimension selector */}
          <div>
            <label className="block text-sm font-medium mb-2">Dimension</label>
            <select
              value={dimension}
              onChange={(e) => setDimension(e.target.value as Dimension)}
              className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground"
            >
              <option value="2d">2D</option>
              <option value="3d">3D</option>
            </select>
          </div>

          {/* Query input */}
          <div className="lg:col-span-2">
            <label className="block text-sm font-medium mb-2">Query (optional)</label>
            <div className="flex gap-2">
              <input
                type="text"
                value={queryInput}
                onChange={(e) => setQueryInput(e.target.value)}
                placeholder="Enter query to visualize..."
                className="flex-1 px-3 py-2 rounded-lg border border-border bg-background text-foreground"
                onKeyPress={(e) => e.key === 'Enter' && handleQuerySubmit()}
              />
              <button
                onClick={handleQuerySubmit}
                className="px-4 py-2 rounded-lg bg-primary text-primary-foreground hover:bg-primary/90 transition-colors"
              >
                Add Query
              </button>
            </div>
          </div>
        </div>

        {/* Action buttons */}
        <div className="flex items-center gap-2 mt-4">
          <button
            onClick={fetchVisualization}
            disabled={loading}
            className="flex items-center gap-2 px-4 py-2 rounded-lg border border-border hover:bg-accent transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <button
            onClick={downloadPlot}
            className="flex items-center gap-2 px-4 py-2 rounded-lg border border-border hover:bg-accent transition-colors"
          >
            <Download className="w-4 h-4" />
            Download
          </button>
        </div>
      </div>

      {/* Visualization */}
      <div className="rounded-lg border border-border bg-card p-6">
        {loading ? (
          <div className="flex items-center justify-center h-[600px]">
            <div className="text-center">
              <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary mx-auto" />
              <p className="text-muted-foreground mt-4">Generating visualization...</p>
            </div>
          </div>
        ) : data ? (
          <Plot
            data={prepareData()}
            layout={{
              autosize: true,
              height: 600,
              paper_bgcolor: 'transparent',
              plot_bgcolor: 'transparent',
              font: {
                color: 'hsl(var(--foreground))',
              },
              scene: dimension === '3d' ? {
                xaxis: { gridcolor: 'hsl(var(--border))' },
                yaxis: { gridcolor: 'hsl(var(--border))' },
                zaxis: { gridcolor: 'hsl(var(--border))' },
              } : undefined,
              xaxis: dimension === '2d' ? { gridcolor: 'hsl(var(--border))' } : undefined,
              yaxis: dimension === '2d' ? { gridcolor: 'hsl(var(--border))' } : undefined,
              hovermode: 'closest',
              showlegend: true,
              legend: {
                bgcolor: 'hsl(var(--card))',
                bordercolor: 'hsl(var(--border))',
                borderwidth: 1,
              },
            }}
            config={{
              responsive: true,
              displayModeBar: true,
              displaylogo: false,
            }}
            style={{ width: '100%' }}
          />
        ) : (
          <div className="flex items-center justify-center h-[600px]">
            <p className="text-muted-foreground">No data to display</p>
          </div>
        )}
      </div>

      {/* Info Panel */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="rounded-lg border border-border bg-card p-4">
          <p className="text-sm text-muted-foreground mb-1">Total Documents</p>
          <p className="text-2xl font-bold">{data?.documents?.length ?? 0}</p>
        </div>
        <div className="rounded-lg border border-border bg-card p-4">
          <p className="text-sm text-muted-foreground mb-1">Clusters</p>
          <p className="text-2xl font-bold">{data?.clusters ?? 0}</p>
        </div>
        <div className="rounded-lg border border-border bg-card p-4">
          <p className="text-sm text-muted-foreground mb-1">Method</p>
          <p className="text-2xl font-bold uppercase">{method}</p>
        </div>
      </div>
    </div>
  )
}
