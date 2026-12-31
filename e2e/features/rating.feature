Feature: Rating

  Scenario: A logged in user sees the rating stars of an album
    Given a user is logged in
    When the user opens the page of the album "1989" by "Taylor Swift"
    Then the "Your rating" stars are on the page
