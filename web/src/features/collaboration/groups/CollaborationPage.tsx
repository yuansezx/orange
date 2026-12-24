import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { Alert, Card, Col, Empty, Row } from 'antd'

import { usePermission } from '@features/auth'

import { GroupDetailPanel } from './components/GroupDetailPanel'
import { GroupListPanel } from './components/GroupListPanel'
import { useGroup, useGroups } from './hooks'
import type { GetGroupsQuery } from './types'

const PAGE_SIZE = 20

/** 协作组工作台：左侧组列表，右侧组详情（概览 / 成员 / 参与关系 / 参与请求）。 */
export default function CollaborationPage() {
  const [params, setParams] = useSearchParams()
  const [page, setPage] = useState(1)
  const [keyword, setKeyword] = useState('')
  const { can } = usePermission()
  const queryClient = useQueryClient()

  const selectedId = params.get('group') ?? undefined
  const tab = params.get('tab') ?? 'overview'
  const canCreate = can('collaboration:group:create')

  const query: GetGroupsQuery = {
    page,
    page_size: PAGE_SIZE,
    keyword: keyword || undefined,
  }
  const { data, isLoading, error } = useGroups(query)
  const { data: group, isLoading: groupLoading, error: groupError } = useGroup(selectedId)

  const replaceParam = (key: string, value?: string) => {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next, { replace: true })
  }

  const selectGroup = (groupId: string) => {
    const next = new URLSearchParams(params)
    next.set('group', groupId)
    next.set('tab', 'overview')
    setParams(next, { replace: true })
  }

  const clearSelection = () => {
    const next = new URLSearchParams(params)
    next.delete('group')
    next.delete('tab')
    setParams(next, { replace: true })
  }

  return (
    <Row gutter={[16, 16]}>
      <Col xs={24} md={8} xl={7}>
        <GroupListPanel
          groups={data?.data ?? []}
          total={data?.total ?? 0}
          loading={isLoading}
          page={page}
          pageSize={PAGE_SIZE}
          selectedId={selectedId}
          keyword={keyword}
          canCreate={canCreate}
          onSearch={(value) => {
            setKeyword(value)
            setPage(1)
          }}
          onPageChange={setPage}
          onSelect={selectGroup}
          onCreated={(created) => {
            // 建组响应已带 owner/my_role；先塞缓存，投影完成前不闪 403
            queryClient.setQueryData(['collab', 'group', created.id], created)
            setKeyword('')
            setPage(1)
            selectGroup(created.id)
          }}
        />
        {error && (
          <Alert type="error" showIcon style={{ marginTop: 12 }}
                 message="协作组列表加载失败" description={error.message} />
        )}
      </Col>

      <Col xs={24} md={16} xl={17}>
        {!selectedId ? (
          <Card>
            <Empty description="选择或创建一个协作组" />
          </Card>
        ) : group ? (
          <GroupDetailPanel
            group={group}
            groups={data?.data ?? []}
            tab={tab}
            onTabChange={(nextTab) => replaceParam('tab', nextTab)}
            onDissolved={clearSelection}
          />
        ) : groupLoading ? (
          <Card loading />
        ) : groupError ? (
          <Alert type="error" showIcon message="协作组加载失败"
                 description={groupError.message} />
        ) : (
          <Card>
            <Empty description="协作组不存在或已解散" />
          </Card>
        )}
      </Col>
    </Row>
  )
}
