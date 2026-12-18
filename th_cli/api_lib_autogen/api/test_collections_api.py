#
# Copyright (c) 2026 Project CHIP Authors
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# flake8: noqa E501
from asyncio import get_event_loop
from typing import IO, TYPE_CHECKING, Any, Coroutine

from th_cli.api_lib_autogen import models as m

if TYPE_CHECKING:
    from th_cli.api_lib_autogen.api_client import ApiClient


class _TestCollectionsApi:
    def __init__(self, api_client: "ApiClient"):
        self.api_client = api_client

    def _build_for_read_test_collections_api_v1_test_collections__get(self) -> Coroutine[Any, Any, m.TestCollections]:
        """
        Read Test Collections
        """
        return self.api_client.request(type_=m.TestCollections, method="GET", url="/api/v1/test_collections/")

    def _build_for_read_runner_options_api_v1_test_collections_runner_options_get(
        self,
    ) -> Coroutine[Any, Any, m.RunnerOptions]:
        """
        Retrieve the options accepted by the SDK Python test runner.

        These are the names (without the leading dashes) that can be used as
        `test_parameters` of Python tests. They are cached when the Python test files
        are generated (backend startup and rescan). If the cache is unavailable,
        `available` is false and `options` is empty: the test parameters of Python
        tests are then not validated when a test run is created.
        """
        return self.api_client.request(
            type_=m.RunnerOptions, method="GET", url="/api/v1/test_collections/runner_options"
        )

    def _build_for_rescan_test_collections_api_v1_test_collections_rescan_post(
        self,
    ) -> Coroutine[Any, Any, m.TestCollections]:
        """
        Rescan Test Collections
        """
        return self.api_client.request(type_=m.TestCollections, method="POST", url="/api/v1/test_collections/rescan")


class AsyncTestCollectionsApi(_TestCollectionsApi):
    async def read_test_collections_api_v1_test_collections__get(self) -> m.TestCollections:
        """
        Read Test Collections
        """
        return await self._build_for_read_test_collections_api_v1_test_collections__get()

    async def read_runner_options_api_v1_test_collections_runner_options_get(self) -> m.RunnerOptions:
        """
        Read Runner Options
        """
        return await self._build_for_read_runner_options_api_v1_test_collections_runner_options_get()

    async def rescan_test_collections_api_v1_test_collections_rescan_post(self) -> m.TestCollections:
        """
        Rescan Test Collections
        """
        return await self._build_for_rescan_test_collections_api_v1_test_collections_rescan_post()


class SyncTestCollectionsApi(_TestCollectionsApi):
    def read_test_collections_api_v1_test_collections__get(self) -> m.TestCollections:
        """
        Read Test Collections
        """
        coroutine = self._build_for_read_test_collections_api_v1_test_collections__get()
        return get_event_loop().run_until_complete(coroutine)

    def read_runner_options_api_v1_test_collections_runner_options_get(self) -> m.RunnerOptions:
        """
        Read Runner Options
        """
        coroutine = self._build_for_read_runner_options_api_v1_test_collections_runner_options_get()
        return get_event_loop().run_until_complete(coroutine)

    def rescan_test_collections_api_v1_test_collections_rescan_post(self) -> m.TestCollections:
        """
        Rescan Test Collections
        """
        coroutine = self._build_for_rescan_test_collections_api_v1_test_collections_rescan_post()
        return get_event_loop().run_until_complete(coroutine)
